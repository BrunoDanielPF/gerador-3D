"""Independent local deformations with frozen cameras and diagonal veto."""

import numpy as np
from .region_shape import TRAIN, CHECK, cross_products, normal_agreement
from .coherent_control import known_cameras
from .texturing import SurfaceRenderer
from .regional_projection import grid


def taper(x):
    v = np.clip(x, 0, 1)
    return v * v * (3 - 2 * v)


def fields(mesh, plan):
    """Use positions only so coincident UV copies receive identical movement."""
    h = mesh.extents[1]
    xyz = np.asarray(mesh.vertices)
    t = (mesh.bounds[1, 1] - xyz[:, 1]) / h
    width = plan["span"]
    x = ((xyz[:, 0] - mesh.bounds[:, 0].mean()) / h - plan["cx"]) / width
    lo, hi = plan["bands"]["ears"]
    points = xyz[(t > lo) & (t < hi) & (abs(x) < 0.6), 2]
    if len(points) < 10:
        return
    z = (xyz[:, 2] - np.percentile(points, [5, 95]).mean()) / (width * h)

    def band(a, b):
        return taper(1 - abs(2 * t - a - b) / (b - a))

    for side, sign in (("minus", -1), ("plus", 1)):
        w = (
            band(lo, hi)
            * taper((sign * x - 0.24) / 0.17)
            * taper((0.81 - sign * x) / 0.15)
            * taper((0.5 - abs(z)) / 0.25)
        )
        yield "ear_" + side, w, [(sign, 0, 0), (0, 1, 0), (0, 0, 1)]
    for name in ("hat", "ornament"):
        if name in plan["bands"]:
            a, b = plan["bands"][name]
            w = band(a, b) * taper(
                ((1.1 if name == "hat" else 0.42) - np.hypot(x, z)) / 0.18
            )
            yield name, w, [(x, 0, z), (0, 1, 0), (0, 0, z)]
    marks = plan.get("features")
    if not marks or marks["human"]:
        return
    _, _, top, height = plan["refs"]["front"]
    a = (marks["cy"] - top) / height
    b = (marks["head"][3] - top) / height
    if not 0 < a < b < 0.5:
        return
    face = band(a - 0.015, b) * taper((z - 0.08) / 0.28)
    yield "muzzle", face * taper((0.36 - abs(x)) / 0.2), [
        (0, 0, 1),
        (0, 1, 0),
        (x * 3, 0, 0),
    ]
    if marks["whiskers"]:
        for side, sign in (("minus", -1), ("plus", 1)):
            w = (
                band(a - 0.005, a + 0.85 * (b - a))
                * taper((sign * x - 0.48) / 0.22)
                * taper((z - 0.12) / 0.28)
            )
            spread = np.clip((a + 0.42 * (b - a) - t) / (0.28 * (b - a)), -1, 1)
            yield "whiskers_" + side, w, [
                (sign, 0, 0),
                (0, 1, 0),
                (0, 0, 1),
                (0, spread, 0),
            ]


def candidate(vertices, faces, normals, weight, direction, step):
    delta = np.column_stack(np.broadcast_arrays(*direction, weight)[:3])
    trial = (vertices + step * weight[:, None] * delta).astype("f4").astype(float)
    if normal_agreement(normals, trial, faces) < 0.94:
        return None
    areas = np.linalg.norm(cross_products(trial, faces), axis=1)
    base = np.linalg.norm(normals, axis=1)
    if np.any((areas < 0.65 * base) | (areas > 1.5 * base)):
        return None
    return trial


def fit(mesh, plan, size=512, *, steps=None):
    if not plan:
        return dict(applied=False, reason="missing evidence")
    renderer = SurfaceRenderer(mesh, clay=True)
    try:
        try:
            report = optimize(mesh, plan, renderer, size, steps=steps)
        except ValueError as exc:
            return dict(applied=False, reason=str(exc))
    finally:
        renderer.close()
    if steps is None and size == 512 and report.get("reason") == "validation":
        return fit(mesh, plan, 384)
    return dict(report, resolution=size)


def optimize(mesh, plan, renderer, size, *, steps=None):
    import cv2

    cameras = known_cameras(mesh)
    targets = {}
    for role, (_, matrix) in cameras.items():
        mask = renderer.render(matrix, size)[:, :, 3] > 0.5
        center, span = grid(mask)
        alpha = plan["refs"][role][1]
        origin, width = grid(alpha)
        scale = span / width
        transform = np.column_stack((np.eye(2) * scale, center - origin * scale))
        targets[role] = (
            cv2.warpAffine(
                alpha.astype("uint8"), transform, (size, size), flags=cv2.INTER_NEAREST
            )
            > 0
        )
    vertices = np.asarray(mesh.vertices, dtype="f4").astype(float)
    buf = np.column_stack((vertices, mesh.vertex_normals)).astype("f4")

    def score(v, roles):
        buf[:, :3] = v
        with renderer.ctx:
            renderer.buffer.write(buf.tobytes())
        return np.array(
            [
                np.count_nonzero(
                    (renderer.render(cameras[r][1], size)[:, :, 3] > 0.5) ^ targets[r]
                )
                for r in roles
            ]
        )

    roles = TRAIN + CHECK
    initial = errors = score(vertices, roles)
    normals = cross_products(vertices, mesh.faces)
    parts = {}
    for name, weight, directions in fields(mesh, plan):
        if steps is not None and name not in steps:
            continue
        info = parts[name] = dict(applied=False, support=int((weight > 0.05).sum()))
        if info["support"] < 3:
            continue
        proposals = []
        for axis, direction in enumerate(directions):
            scales = (-0.012, -0.006, -0.003, 0.003, 0.006, 0.012)
            if steps is not None:
                if axis != steps[name][0]:
                    continue
                scales = (steps[name][1],)
            for scale in scales:
                trial = candidate(
                    vertices,
                    mesh.faces,
                    normals,
                    weight,
                    direction,
                    scale * mesh.extents[1],
                )
                if trial is None:
                    continue
                train = score(trial, TRAIN)
                if (
                    train.sum() + 2 <= errors[:4].sum()
                    and (train - errors[:4]).max() <= 3
                ):
                    proposals.append((int(train.sum()), axis, scale, train, trial))
        for _, axis, scale, train, trial in sorted(proposals, key=lambda p: p[0]):
            check = score(trial, CHECK)
            if check.sum() >= errors[4:].sum() or (check - errors[4:]).max() > 3:
                continue
            new = np.r_[train, check]
            info.update(
                applied=True, axis=axis, scale=scale, gain=(errors - new).tolist()
            )
            vertices, errors = trial, new
            break
    validation = {}
    if errors.sum() < initial.sum():
        # A second raster size rejects gains caused only by quantization.
        before, after = verify(
            renderer, buf, cameras, plan, np.asarray(mesh.vertices), vertices, roles
        )
        if after[:4].sum() >= before[:4].sum() or after[4:].sum() >= before[4:].sum():
            return dict(
                applied=False,
                reason="validation",
                parts=parts,
                before=before.tolist(),
                after=after.tolist(),
            )
        validation = dict(before=before.tolist(), after=after.tolist())
        mesh.vertices = vertices
    return dict(
        applied=bool(errors.sum() < initial.sum()),
        parts=parts,
        roles=list(roles),
        validation=validation,
        before=initial.tolist(),
        after=errors.tolist(),
    )


def verify(renderer, buf, cameras, plan, old, new, roles):
    import cv2

    size = 640
    result = []
    for role in roles:
        masks = []
        for v in (old, new):
            buf[:, :3] = v
            with renderer.ctx:
                renderer.buffer.write(buf.tobytes())
            masks.append(renderer.render(cameras[role][1], size)[:, :, 3] > 0.5)
        center, span = grid(masks[0])
        alpha = plan["refs"][role][1]
        origin, width = grid(alpha)
        scale = span / width
        matrix = np.column_stack((np.eye(2) * scale, center - origin * scale))
        target = (
            cv2.warpAffine(
                alpha.astype("uint8"), matrix, (size, size), flags=cv2.INTER_NEAREST
            )
            > 0
        )
        result.append([np.count_nonzero(mask ^ target) for mask in masks])
    return np.array(result).T
