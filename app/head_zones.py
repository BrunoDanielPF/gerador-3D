"""Optional corrections on final Y-up geometry with unchanged UV topology."""

import numpy as np
from PIL import Image
from .region_shape import (
    ANGLES,
    TRAIN,
    CHECK,
    sections,
    cross_products,
    normal_agreement,
)

PROMPTS = (
    "ear. human ear. animal ear. hair. beard.",
    "hat. hat brim. hat band. orange fruit. leaf. scarf.",
)


def evidence(folder, views):
    def ears(role):
        return [
            a
            for a in views.get(role, [])
            if "ear" in a["label"].split() and a["score"] > 0.28 and a["box"][1] < 190
        ]

    front = sorted(ears("front"), key=lambda a: -a["score"])
    if not front:
        return None
    x, y, u, v = front[0]["box"]
    pair = [
        a["box"]
        for a in front
        if abs(a["box"][1] - y) < (v - y) * 0.35
        and (a["box"][0] - 256) * (x - 256) < 0
        and abs(a["box"][0] + a["box"][2] + x + u - 1024) < 60
    ]
    if not pair or not 7 < u - x < 65 or not 12 < v - y < 70:
        return None
    for role in ("left", "right"):
        if not any(abs(i["box"][1] - y) < 0.55 * (v - y) for i in ears(role)):
            return None
    refs = {}
    for role in ANGLES:
        with Image.open(folder / (role + ".png")) as im:
            rgba = np.asarray(im.convert("RGBA").resize((512, 512)))
        alpha = rgba[:, :, 3] > 127
        rows = np.where(alpha)[0]
        if not len(rows):
            return None
        refs[role] = (rgba, alpha, int(rows.min()), int(np.ptp(rows)))
    _, mask, top, height = refs["front"]
    if (
        any(r[3] < 100 for r in refs.values())
        or height < 100
        or not 0 < (y - top) / height < 0.25
    ):
        return None
    y0 = (y - top) / height
    y1 = (v - top) / height
    span = abs((x + u - pair[0][0] - pair[0][2]) / 2) / height
    xs = np.where(mask)[1]
    cx = ((x + u + pair[0][0] + pair[0][2]) / 4 - (xs.min() + xs.max()) / 2) / height
    if not 0.1 < span < 0.43 or y1 > 0.32:
        return None
    hats = sum(
        any(
            "hat" in i["label"].split()
            and i["score"] > 0.38
            and i["box"][1] < y
            and i["box"][2] - i["box"][0] > span * height
            for i in items
        )
        for items in views.values()
    )
    bands = {"ears": (y0, y1)}
    if hats >= 4:
        bands["hat"] = (0.015, y0)
        rgba, alpha, t, h = refs["back"]
        # Hair is inferred only from a dark patch below the hat in the rear.
        sample = rgba[
            int(t + y0 * h) : int(t + (y1 + 0.03) * h),
            int(256 - span * h * 0.30) : int(256 + span * h * 0.30),
        ]
        if (
            sample.size
            and np.mean((sample[:, :, 0] < 120) & (sample[:, :, 3] > 127)) > 0.32
        ):
            bands["hair"] = (y0, y1 + 0.035)
    elif (
        sum(
            any(
                "fruit" in i["label"] and i["box"][1] < y and i["score"] > 0.3
                for i in items
            )
            for items in views.values()
        )
        >= 3
    ):
        bands["ornament"] = (0.008, y0 + 0.008)
    return dict(cx=float(cx), span=float(span), bands=bands, refs=refs)


def shape(mesh, plan):
    levels = np.linspace(0.008, max(b for a, b in plan["bands"].values()) + 0.012, 68)
    height = mesh.extents[1]
    xyz = np.array(mesh.vertices)
    t = (mesh.bounds[1, 1] - xyz[:, 1]) / height
    cx = mesh.bounds[:, 0].mean() + height * plan["cx"]
    width = height * plan["span"]
    x = (xyz[:, 0] - cx) / width
    a, b = plan["bands"]["ears"]
    points = xyz[(t > a) & (t < b) & (abs(x) < 0.55)]
    if len(points) < 10:
        return {"reason": "sparse"}
    cz = np.mean(np.percentile(points[:, 2], [5, 95]))
    z = (xyz[:, 2] - cz) / width
    directions = np.array(
        [[np.cos(np.radians(d)), -np.sin(np.radians(d))] for d in ANGLES.values()]
    )
    target = []
    for role in ANGLES:
        _, alpha, top, h = plan["refs"][role]
        rows = alpha[top + np.rint(h * levels).astype(int)]
        if not rows.any(axis=1).all():
            return {"reason": "disconnected"}
        target.append((511 - rows.argmax(1) - rows[:, ::-1].argmax(1)) / h)
    target = np.array(target)
    train = [list(ANGLES).index(r) for r in TRAIN]
    check = [list(ANGLES).index(r) for r in CHECK]

    def error(m):
        projected = (
            np.array(
                [np.ptp(row @ directions.T, axis=0) for row in sections(m, levels)]
            ).T
            / height
        )
        return abs(projected - target)

    baseline = error(mesh)
    initial = baseline.copy()
    old = cross_products(xyz, mesh.faces)
    stats = {}

    def smooth(q):
        r = np.clip(q, 0, 1)
        return r * r * (3 - 2 * r)

    for name, (lo, hi) in plan["bands"].items():
        mask = (levels >= lo) & (levels <= hi)
        if not mask.any() or hi <= lo:
            continue
        vertical = smooth(1 - abs(2 * t - lo - hi) / (hi - lo))
        move = np.zeros_like(xyz)
        if name == "ears":
            move[:, 0] = (
                np.sign(x)
                * vertical
                * smooth((abs(x) - 0.24) / 0.16)
                * smooth((0.76 - abs(x)) / 0.16)
                * smooth((0.5 - abs(z)) / 0.25)
            )
        elif name == "hair":
            move[:, 2] = (
                -vertical * smooth((-z - 0.1) / 0.22) * smooth((0.52 - abs(x)) / 0.2)
            )
        else:
            radius = np.hypot(x, z)
            zone = smooth(((1.06 if name == "hat" else 0.38) - radius) / 0.16)
            move[:, 0] = x * vertical * zone
            move[:, 2] = z * vertical * zone

        def score(e, idx):
            return float(e[idx][:, mask].mean())

        best = score(baseline, train)
        winner = None
        bases = []
        gradients = []
        # Compare full-height adjustment to local changes in the upper
        # and lower portions. Constrain combined steps with all views.
        for variant in (
            "whole",
            "upper",
            "lower",
            "depth",
            "width",
            "lift",
            "tilt",
            "spread",
            *(f"slice{axis}{i}" for axis in "xz" for i in range(4)),
        ):
            local = move.copy()
            if variant.startswith("slice"):
                if name not in ("ears", "hair"):
                    continue
                i = int(variant[-1])
                zone = smooth(1 - abs((t - lo) / (hi - lo) - (i + 0.5) / 4) * 4)
                if name == "ears":
                    zone *= (
                        smooth((abs(x) - 0.28) / 0.13)
                        * smooth((0.76 - abs(x)) / 0.16)
                        * smooth((0.55 - abs(z)) / 0.2)
                    )
                else:
                    zone *= smooth((-z - 0.1) / 0.22) * smooth((0.52 - abs(x)) / 0.2)
                local[:] = 0
                if variant[5] == "x":
                    local[:, 0] = zone * np.sign(x) if name == "ears" else zone * x
                else:
                    local[:, 2] = zone * z
            if variant == "upper":
                local *= smooth((hi - t) / (hi - lo) * 2 - 0.5)[:, None]
            if variant == "lower":
                local *= smooth((t - lo) / (hi - lo) * 2 - 0.5)[:, None]
            if variant == "depth":
                if name != "hat":
                    continue
                local[:, 0] = 0
            if variant == "width":
                if name != "hat":
                    continue
                local[:, 2] = 0
            if variant in ("lift", "tilt", "spread"):
                if name != "ears":
                    continue
                tip = smooth((hi - t) / (hi - lo)) * smooth(
                    1 + (t - lo) / (0.48 * (hi - lo))
                )
                tip *= (
                    smooth((abs(x) - 0.22) / 0.18)
                    * smooth((0.73 - abs(x)) / 0.14)
                    * smooth((0.46 - abs(z)) / 0.2)
                )
                local[:] = 0
                if variant == "lift":
                    local[:, 1] = tip * 0.45
                elif variant == "tilt":
                    local[:, 2] = tip
                else:
                    local[:, 0] = np.sign(x) * tip
            # Local basis functions allow opposing corrections above and
            # below a contour instead of scaling the entire component.
            if np.any(local):
                bases.append(local)
                probe = mesh.copy()
                probe.vertices = mesh.vertices + 0.005 * width * local
                gradients.append((error(probe) - baseline) / 0.005)
            for step in (-0.04, 0.04, -0.08, 0.08):
                trial = mesh.copy()
                trial.vertices = mesh.vertices + width * step * local
                minimum = normal_agreement(old, trial.vertices, mesh.faces)
                if minimum < 0.45:
                    continue
                e = error(trial)
                if score(e, train) < best and np.all(
                    e[train].mean(1) <= baseline[train].mean(1) + 1e-8
                ):
                    best = score(e, train)
                    winner = trial, e, step, variant
        if bases:
            from scipy.optimize import linprog

            grad = np.stack(gradients, axis=-1)
            solution = linprog(
                grad[train][:, mask].mean(axis=(0, 1)),
                A_ub=grad.mean(1),
                b_ub=np.zeros(len(ANGLES)),
                bounds=(-0.06, 0.06),
                method="highs",
            )
            if solution.success:
                move = sum(w * basis for w, basis in zip(solution.x, bases))
                amplitude = np.linalg.norm(move, axis=1).max()
                move *= min(1, 0.07 / max(amplitude, 1e-7))
                for strength in (1.0, 0.5, 0.25):
                    trial = mesh.copy()
                    trial.vertices = mesh.vertices + width * strength * move
                    if normal_agreement(old, trial.vertices, mesh.faces) < 0.45:
                        continue
                    e = error(trial)
                    if (
                        np.all(e.mean(1) <= baseline.mean(1) + 1e-8)
                        and score(e, train) < 0.98 * score(baseline, train)
                        and score(e, check) < 0.98 * score(baseline, check)
                    ):
                        winner = trial, e, strength, "combined"
                        best = score(e, train)
                        break
        if not winner:
            stats[name] = dict(applied=False, reason="No gain")
            continue
        trial, e, step, variant = winner
        before, after = score(baseline, check), score(e, check)
        accept = bool(
            after < before * 0.98
            and best < score(baseline, train) * 0.98
            and np.all(e.mean(1) <= initial.mean(1) + 1e-7)
        )
        stats[name] = dict(
            applied=accept,
            step=step,
            variant=variant,
            cardinal=[score(baseline, train), best],
            diagonal=[before, after],
        )
        if accept:
            mesh.vertices = trial.vertices.copy()
            baseline = e
    return stats


def stitch(mesh, plan, probe=None, midpoint=False, only=None, *, body=False):
    """Reconcile paired UV cut edges without blurring the entire texture."""
    from scipy.sparse import csr_matrix

    material = mesh.visual.material
    image = np.asarray(material.baseColorTexture.convert("RGB"))[::-1].copy()
    h, w = image.shape[:2]
    uv = mesh.visual.uv
    _, ids = np.unique(mesh.vertices, axis=0, return_inverse=True)
    edges = mesh.edges
    keys = ids.reshape(-1)[edges]
    ordered = np.take_along_axis(edges, np.argsort(keys, axis=1), axis=1)
    _, groups, counts = np.unique(
        np.sort(keys, axis=1), axis=0, return_inverse=True, return_counts=True
    )
    first = np.argsort(groups.reshape(-1))
    pairs = ordered[first]
    start = np.cumsum(counts) - counts
    start = start[counts == 2]
    a, b = pairs[start], pairs[start + 1]
    mid = mesh.vertices[a].mean(1)
    t = (mesh.bounds[1, 1] - mid[:, 1]) / mesh.extents[1]
    if body:
        # Both ends must lie below the protected portrait band. Reject creases
        # where adjacent surfaces could carry different materials.
        normals = mesh.face_normals[mesh.edges_face[first]]
        smooth = np.sum(normals[start] * normals[start + 1], axis=1) > 0.90
        lower = (mesh.bounds[1, 1] - mesh.vertices[a, 1].max(axis=1)) / mesh.extents[1]
        allowed = smooth & (lower >= 0.4)
        flags = {"middle": allowed & (t < 0.72), "base": allowed & (t >= 0.72)}
    else:
        lateral = (
            abs((mid[:, 0] - mesh.bounds[:, 0].mean()) / mesh.extents[1] - plan["cx"])
            / plan["span"]
        )
        lo, hi = plan["bands"]["ears"]
        flags = {"ears": (t > lo) & (t < hi) & (lateral > 0.28) & (lateral < 0.75)}
        for name, (top, bottom) in plan["bands"].items():
            if name == "ears":
                continue
            mask = (t >= top) & (t <= bottom)
            if name == "hair":
                mask &= (mid[:, 2] < mesh.bounds[:, 2].mean()) & (lateral < 0.48)
            elif name == "ornament":
                mask &= lateral < 0.38
            else:
                mask &= lateral < 1
            flags[name] = mask
    if only:
        flags = {only: flags[only]}
    use = (a != b).any(1) & np.logical_or.reduce(list(flags.values()))
    if not use.any():
        return dict(applied=False)
    flags = {k: m[use] for k, m in flags.items() if m[use].any()}
    a, b = a[use], b[use]

    def sample(weight):
        coords = uv[np.stack([a, b])] @ np.diag([w, h])
        xy = coords[:, :, 0] * (1 - weight) + coords[:, :, 1] * weight - 0.5
        x, y = xy.reshape(-1, 2).T
        i, j = np.floor(x).astype(int), np.floor(y).astype(int)
        dx, dy = x - i, y - j
        weights = np.column_stack(
            [(1 - dx) * (1 - dy), dx * (1 - dy), (1 - dx) * dy, dx * dy]
        )
        weights[len(a) :] *= -1
        columns = np.clip(j[:, None] + [0, 0, 1, 1], 0, h - 1) * w + np.clip(
            i[:, None] + [0, 1, 0, 1], 0, w - 1
        )
        return csr_matrix(
            (
                weights.ravel(),
                (np.tile(np.arange(len(a)), 2).repeat(4), columns.ravel()),
            ),
            shape=(len(a), h * w),
        )

    from scipy.sparse import vstack

    train = vstack(
        [
            sample(x)
            for x in (
                (0.5,) if midpoint else (0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9)
            )
        ],
        format="csr",
    )
    validation = [sample(v) for v in (probe or (0.25, 0.75))]
    # Solve only for texels touched by seam samples.
    active_columns = np.unique(
        np.concatenate([m.indices for m in [train, *validation]])
    )

    def compact(m):
        return csr_matrix(
            (m.data, np.searchsorted(active_columns, m.indices), m.indptr),
            shape=(m.shape[0], len(active_columns)),
        )

    train = compact(train)
    validation = [compact(m) for m in validation]
    pixels = image.reshape(-1, 3)[active_columns].astype(float)

    def errors(rgb):
        return np.mean([abs(s @ rgb).mean(1) for s in validation], axis=0)

    before = errors(pixels)
    if probe:
        return dict(
            mean=float(before.mean()),
            p95=float(np.percentile(before, 95)),
            regions={k: float(before[m].mean()) for k, m in flags.items()},
        )
    objective = train @ pixels
    # Limit color movement across strong natural material boundaries.
    residual = np.clip(objective, -24, 24)
    denom = np.asarray(train.multiply(train).sum(axis=1)).ravel()
    step = train.T @ (residual / np.maximum(denom[:, None], 0.1))
    step /= np.maximum(1, np.asarray(abs(train).sum(axis=0)).reshape(-1, 1))
    if body:
        # Freeze the entire sampling footprint of high-contrast boundaries.
        strong = np.max(abs(objective).reshape(-1, len(a), 3), axis=(0, 2)) > 32
        if strong.any():
            step[
                np.unique(train[np.tile(strong, train.shape[0] // len(a))].indices)
            ] = 0
    active = np.flatnonzero(np.any(step != 0, axis=1))
    best = before
    selected = None
    scores = {}
    for strength in (0.35, 0.75):
        rgb = pixels.copy()
        rgb[active] = np.rint(
            np.clip(pixels[active] - np.clip(step[active] * strength, -12, 12), 0, 255)
        )
        after = errors(rgb)
        scores[str(strength)] = float(after.mean())
        if (
            after.mean() < best.mean()
            and np.percentile(after, 95) <= np.percentile(before, 95)
            and all(after[m].mean() <= before[m].mean() for m in flags.values())
        ):
            best = after
            selected = rgb
    if selected is not None:
        image.reshape(-1, 3)[active_columns] = selected
        material.baseColorTexture = Image.fromarray(image[::-1])
    return dict(
        applied=selected is not None,
        n=len(a),
        mean=[float(before.mean()), float(best.mean())],
        scores=scores,
        regions={
            k: [float(before[m].mean()), float(best[m].mean())]
            for k, m in flags.items()
        },
    )


def apply_zones(mesh, plan, *, materials_enabled=True):
    if not plan or mesh.extents[1] <= 0 or getattr(mesh.visual, "uv", None) is None:
        return dict(applied=False)
    texture = getattr(mesh.visual.material, "baseColorTexture", None)
    if texture is None or texture.mode != "RGB":
        return dict(applied=False)
    candidate = mesh.copy()
    try:
        geometry = shape(candidate, plan)
    except ValueError:
        return dict(applied=False, reason="missing sections")
    if "reason" in geometry:
        return dict(applied=False, **geometry)
    moved = any(v["applied"] for v in geometry.values())
    if moved:
        mesh.vertices = candidate.vertices.copy()
    seams = stitch(mesh, plan)
    from .material_regions import complete_hat

    materials = complete_hat(mesh, plan) if materials_enabled else dict(applied=False)
    from .surface_materials import paint

    surface = (
        paint(mesh, plan, plan.get("features"))
        if materials_enabled
        else dict(applied=False)
    )
    return dict(
        applied=moved or seams["applied"] or materials["applied"] or surface["applied"],
        surface=surface,
        geometry=geometry,
        seams=seams,
        materials=materials,
    )
