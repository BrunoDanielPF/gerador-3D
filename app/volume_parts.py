"""Closed, separately exportable regions from frontal masks and an existing solid."""

import cv2
import manifold3d as md
import numpy as np
import trimesh
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree
from skimage.measure import marching_cubes


def masks(plan):
    if not plan or not plan.get("features"):
        return {}
    rgba, alpha, top, h = plan["refs"]["front"]
    marks = plan["features"]
    y, x = np.indices(alpha.shape)
    cx = marks["cx"]
    span = plan["span"] * h
    lo, hi = plan["bands"]["ears"]
    t = (y - top) / h
    result = {}
    for name in ("ornament", "hat"):
        if name in plan["bands"]:
            end = plan["bands"][name][1]
            result[name] = (
                alpha
                & (t <= end)
                & (abs(x - cx) < span * (1.12 if name == "hat" else 0.4))
            )
    for side, s in (("minus", -1), ("plus", 1)):
        dx = s * (x - cx) / span
        radius = 0.09 if marks["human"] else 0.19
        ellipse = ((dx - 0.5) / radius) ** 2 + (
            (t - (lo + hi) / 2) / (0.55 * (hi - lo))
        ) ** 2
        result["ear_" + side] = alpha & (ellipse <= 1) & (t >= lo)
    if not marks["human"]:
        bottom = marks["head"][3]
        cy = marks["cy"]
        band = (y >= cy) & (y < bottom)
        dark = rgba[:, :, :3].mean(2) < 105
        result["muzzle"] = alpha & band & (abs(x - cx) < span * 0.40) & dark
        if marks["whiskers"]:
            for side, s in (("minus", -1), ("plus", 1)):
                result["whiskers_" + side] = (
                    alpha
                    & band
                    & (s * (x - cx) > 0.5 * span)
                    & (abs(x - cx) < span)
                    & dark
                )
    return {k: m for k, m in result.items() if m.sum() >= 12}


def solid(mesh):
    m = trimesh.Trimesh(mesh.vertices, mesh.faces, process=True)
    if not m.is_volume:
        raise ValueError("Expected a closed oriented input")
    obj = md.Manifold(
        md.Mesh64(np.array(m.vertices), np.array(m.faces, dtype=np.uint64))
    )
    if obj.is_empty() or obj.status() != md.Error.NoError:
        raise ValueError("Invalid manifold")
    return obj


def surface(obj):
    raw = obj.to_mesh64()
    return trimesh.Trimesh(raw.vert_properties[:, :3], raw.tri_verts, process=False)


def cutter(mesh, plan, name, mask):
    # Signed distances keep thin strokes usable between reference pixels.
    _, _, top, h = plan["refs"]["front"]
    marks = plan["features"]
    span = plan["span"]
    length = mesh.extents[1]
    width = length * span
    cx = mesh.bounds[:, 0].mean() + length * plan["cx"]
    t = (mesh.bounds[1, 1] - mesh.vertices[:, 1]) / length
    lo, hi = plan["bands"]["ears"]
    pts = mesh.vertices[
        (t > lo) & (t < hi) & (abs(mesh.vertices[:, 0] - cx) < 0.6 * width), 2
    ]
    if len(pts) < 10:
        return None
    cz = np.percentile(pts, [5, 95]).mean()
    # Coordinates are expressed in units of ear separation.
    yy, xx = np.where(mask)
    origin = np.array([cx, mesh.bounds[1, 1], cz])

    def axis(a, b):
        return np.linspace(a - 0.12, b + 0.12, max(12, round((b - a + 0.24) * 48)))

    u = axis(
        (xx.min() - marks["cx"]) / (span * h), (xx.max() - marks["cx"]) / (span * h)
    )
    v = axis((top - yy.max()) / (span * h), (top - yy.min()) / (span * h))
    if name == "hat":
        v = axis(v[0] - 0.35, v[-1])
    x, y = np.meshgrid(u, v, indexing="ij")
    sd = cv2.distanceTransform(
        mask.astype("uint8"), cv2.DIST_L2, 5
    ) - cv2.distanceTransform((~mask).astype("uint8"), cv2.DIST_L2, 5)
    d = cv2.remap(
        sd,
        (marks["cx"] + x * span * h).astype("f"),
        (top - y * span * h).astype("f"),
        cv2.INTER_LINEAR,
        borderValue=-100,
    ) / (span * h)
    near, far = -0.46, 0.46
    pad = 0.035
    if name == "hat":
        near, far = -1.15, 1.15
    elif name == "ornament":
        near, far = -0.78, 0.78
        pad = 0.058
    elif name == "muzzle":
        near, far = 0.53, 1.35
        pad = 0.075
    elif name.startswith("whiskers"):
        near, far = 0.31, 1.25
        pad = 0.055
    elif name.startswith("ear"):
        near, far = -0.36, 0.30
    z = axis(near, far)
    field = np.minimum((d + pad)[:, :, None], np.minimum(z - near, far - z))
    if name == "hat":
        # Extend the brim behind the visible front edge without cutting the face.
        edge = plan["bands"]["hat"][1] / span
        radius = np.hypot(x[:, :, None], z)
        brim = np.clip((radius - 0.5) * 0.7, 0, 0.25)
        field = np.minimum(1.15 - radius, y[:, :, None] + edge - 0.03 - 0.41 * z + brim)
        field = np.minimum(field, np.minimum(z - near, far - z))
        field = np.minimum(
            field, np.minimum(v[-1] - y - 0.01, y - v[0] - 0.01)[:, :, None]
        )
        field = np.minimum(
            field, np.minimum(u[-1] - x - 0.01, x - u[0] - 0.01)[:, :, None]
        )
    field = gaussian_filter(field, 0.85)
    if field.max() <= 0:
        return None
    verts, faces, _, _ = marching_cubes(field, 0, allow_degenerate=False)
    xyz = np.column_stack(
        [np.interp(col, np.arange(len(a)), a) for col, a in zip(verts.T, (u, v, z))]
    )
    tool = trimesh.Trimesh(origin + width * xyz, faces)
    if tool.volume < 0:
        tool.invert()
    if not tool.is_volume:
        return None
    return solid(tool).simplify(width * 0.006)


def separate(mesh, plan):
    regions = masks(plan)
    if not regions:
        return {"body": mesh}, {}
    body = solid(mesh)
    total = body.volume()
    parts = {}
    for name, mask in regions.items():
        tool = cutter(mesh, plan, name, mask)
        if tool is None:
            continue
        piece, rest = body.split(tool)
        if piece.is_empty() or rest.is_empty():
            continue
        fragments = piece.decompose()
        component = max(fragments, key=lambda m: m.volume())
        if (
            not total * 0.00001
            < component.volume()
            < total * (0.30 if name == "hat" else 0.18)
        ):
            continue
        remaining = rest if len(fragments) == 1 else body - component
        # Carry islands detached by this cut along with the moving part.
        islands = remaining.decompose()
        if len(islands) > 1:
            main = max(islands, key=lambda m: m.volume())
            tree = cKDTree(surface(component).vertices)
            extra = [
                m
                for m in islands
                if m is not main
                and 0 < m.volume() < total * 0.0005
                and tree.query(surface(m).vertices)[0].min() < 1e-7
            ]
            if extra:
                component = md.Manifold.batch_boolean(
                    [component, *extra], md.OpType.Add
                )
                remaining = md.Manifold.compose([m for m in islands if m not in extra])
        if remaining.status() != md.Error.NoError or remaining.is_empty():
            continue
        parts[name] = surface(component.simplify(1e-6))
        body = remaining
    parts["body"] = surface(body.simplify(1e-6))
    if (
        not all(m.is_volume for m in parts.values())
        or abs(sum(m.volume for m in parts.values()) - total) > total * 1e-6
    ):
        raise ValueError("Split failed volume checks")
    return parts, regions
