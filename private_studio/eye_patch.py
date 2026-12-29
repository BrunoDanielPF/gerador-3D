"""Experimental local eye projection with one surface patch per confirmed feature."""

import json
import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt, map_coordinates
from app.rigid_parts import digest
from app.texturing import SurfaceRenderer, rasterize_uv
from .silhouette import align

ROLES = ("front", "front_left", "front_right")


def eyes(items):
    found = []
    for item in sorted(items, key=lambda r: -r["score"]):
        if item["label"] != "eye" or item["score"] < 0.22:
            continue
        box = np.asarray(item["box"], float).reshape(2, 2)
        size = box[1] - box[0]
        center = box.mean(0)
        if size.min() < 3 or not 0.4 < size[0] / size[1] < 1.9:
            continue
        if not np.isfinite(box).all() or box.min() < 0 or box.max() > 512:
            continue
        if any(
            np.linalg.norm(c - center) < 0.52 * max(w.max(), size.max())
            for c, w, _ in found
        ):
            continue
        found.append((center, size, item["score"]))
    return found


def anchors(views):
    front = eyes(views["front"])
    if len(front) == 1:
        center, size, score = front[0]
        if score < 0.4 or size.min() < 40 or abs(center[0] - 256) > 0.2 * size[0]:
            return
    elif len(front) == 2:
        front.sort(key=lambda v: v[0][0])
        (a, u, _), (b, v, _) = front
        span = b[0] - a[0]
        if not (
            a[0] < 256 < b[0]
            and 1.12 * max(u[0], v[0]) < span < 4.8 * min(u[0], v[0])
            and abs(a[1] - b[1]) < 0.14 * span
            and abs((a[0] + b[0]) / 2 - 256) < 0.2 * span
            and np.min(np.minimum(u / v, v / u)) > 0.6
        ):
            return
    else:
        return
    result = {"front": front}
    for role in ROLES[1:]:
        options = eyes(views[role])
        if not options:
            return
        c, w, s = options[0]
        if len(front) == 1 and (
            s < 0.34 or (c[0] - 256) * (1 if role == "front_left" else -1) >= 0
        ):
            return
        if np.min(np.minimum(w / front[0][1], front[0][1] / w)) < 0.48:
            return
        result[role] = [(c, w, s)]
    return result


def project(xyz, matrix):
    return (xyz @ matrix[:2, :3].T + matrix[:2, 3]) * [256, -256] + 255.5


def fit(mesh, folder):
    obs = json.loads((folder / "observations.json").read_text())
    boxes = anchors(obs["views"])
    if not boxes:
        return
    transforms = {}
    views = align(mesh, folder, 512, transforms=transforms)
    for role in ROLES:
        if digest(folder / "references" / (role + ".png")) != obs["sha256"][role]:
            raise ValueError("Reference changed")
        matrix, ref = views[role]
        shift = round(
            float(
                project(mesh.vertices, matrix)[:, 1].min()
                - np.where(ref[:, :, 3] > 127)[0].min()
            )
        )
        if abs(shift) > 24:
            return
        ref = np.roll(ref, shift, axis=0)
        if shift < 0:
            ref[shift:] = 0
        if shift > 0:
            ref[:shift] = 0
        views[role] = (matrix, ref)
        sc, off = transforms[role]
        transforms[role] = (sc, off + [0, shift])
    renderer = SurfaceRenderer(mesh, clay=True)
    try:
        depth = renderer.render(views["front"][0], 512, positions=True)
    finally:
        renderer.close()
    scale, offset = transforms["front"]
    pairs = []
    for c, w, _ in boxes["front"]:
        transformed = c * scale + offset
        x, y = np.rint(transformed).astype(int)
        if not (0 <= x < 512 and 0 <= y < 512 and depth[y, x, 3] > 0.5):
            return
        pairs.append((transformed, w * scale, depth[y, x, :3]))
    residuals = [[] for _ in pairs]
    for role in ROLES[1:]:
        i = len(pairs) - 1 if role == "front_left" else 0
        center, w, point = pairs[i]
        c, size, _ = boxes[role][0]
        sc, off = transforms[role]
        residual = c * sc + off - project(point, views[role][0])
        if np.linalg.norm(residual) > 1.2 * w.max():
            return
        # Into frontal pixel coordinates under the orthographic 45 degree orbit.
        residuals[i].append(residual * [np.sqrt(2), 1])
    shifts = [
        np.clip(np.mean(d, axis=0) * 0.4, -w * 0.3, w * 0.3)
        for d, (_, w, _) in zip(residuals, pairs, strict=True)
    ]
    return boxes, pairs, shifts, depth, views["front"]


def variants(mesh, fit_result, folder):
    boxes, pairs, shifts, depth, (matrix, reference) = fit_result
    tex = np.asarray(mesh.visual.material.baseColorTexture.convert("RGB"))[::-1].copy()
    pos, norm = rasterize_uv(
        mesh, mesh.faces, mesh.visual.uv, np.arange(len(mesh.vertices)), len(tex)
    )
    surface = pos[:, :, 3] > 0.5
    xyz = pos[surface, :3]
    uv = project(xyz, matrix)
    x, y = np.rint(uv).astype(int).clip(0, 511).T
    gap = np.linalg.norm(xyz - depth[y, x, :3], axis=1)
    facing = norm[surface, :3] @ (-matrix[2, :3] / np.linalg.norm(matrix[2, :3]))
    visible = (
        (depth[y, x, 3] > 0.5) & (gap < mesh.extents.max() * 0.009) & (facing > 0.12)
    )
    # A single source covers the eye and its surrounding skin. Never reproject the back of the head.
    distance, indices = distance_transform_edt(~surface, return_indices=True)
    results = {}
    for kind in ["front", "matched"]:
        closest = np.full(len(x), np.inf)
        dest = uv.copy()
        for (center, width, _), shift in zip(pairs, shifts, strict=True):
            delta = shift if kind == "matched" else np.zeros(2)
            radius = np.linalg.norm((uv - center - delta) / width, axis=1)
            nearer = radius < closest
            closest[nearer] = radius[nearer]
            dest[nearer] = uv[nearer] - delta * np.clip(
                1.7 - radius[nearer, None], 0, 1
            )
        use = visible & (closest < 1.6)
        sample = dest[use][:, ::-1].T
        colors = np.stack(
            [
                map_coordinates(layer, sample, order=1)
                for layer in reference.transpose(2, 0, 1)
            ],
            axis=1,
        )
        alpha = np.clip((1.6 - closest[use]) / 0.45, 0, 1) * (colors[:, 3] > 245)
        mask = np.zeros_like(surface)
        mask[surface] = use
        image = tex.copy()
        image[mask] = np.rint(
            alpha[:, None] * colors[:, :3] + (1 - alpha[:, None]) * image[mask]
        ).astype("uint8")
        affected = (tex != image).any(2)
        border = (~surface) & (distance <= 8) & affected[tuple(indices)]
        image[border] = image[indices[0, border], indices[1, border]]
        results[kind] = Image.fromarray(image[::-1])
    transforms = {}
    _, ref = align(mesh, folder, 512, transforms=transforms)["front"]
    scale, offset = transforms["front"]
    image = tex.copy()
    centers = []
    if len(boxes["front"]) == 2:
        for c, w, _ in boxes["front"]:
            centers.append((c * scale + offset, w * scale))
    rgb = tex[surface]
    cleaned = erase_satellites(xyz, uv, rgb, centers, ref, matrix[0, 0] * 256)
    image[surface] = cleaned
    affected = (tex != image).any(2)
    border = (~surface) & (distance <= 8) & affected[tuple(indices)]
    image[border] = image[indices[0, border], indices[1, border]]
    results["selective"] = Image.fromarray(image[::-1])
    return results


def erase_satellites(xyz, uv, rgb, centers, ref, scale):
    from scipy.spatial import cKDTree
    from scipy.sparse.csgraph import connected_components

    if len(centers) != 2 or max(w.max() for _, w in centers) > 16:
        return rgb
    planned = []
    for side, (center, w) in zip((-1, 1), centers, strict=True):
        x, y = np.rint(center).astype(int)
        if not (4 <= x < 508 and 4 <= y < 508):
            return rgb
        region = ref[y - 3 : y + 4, x - 3 : x + 4]
        if region[:, :, 3].min() < 230:
            return rgb
        dark = np.percentile(region[:, :, :3].reshape(-1, 3), 12, axis=0)
        if dark.max() > 88:
            return rgb
        local = (uv - center) / w
        candidates = (np.linalg.norm(local, axis=1) < 3) & (xyz[:, 2] > 0)
        ids = np.flatnonzero(candidates)
        points = xyz[ids] * scale
        colors = rgb[ids].astype(float)
        close = np.abs(colors - dark).max(1) < 26
        if close.sum() < 8 or close.sum() > 8000:
            return rgb
        tree = cKDTree(points[close])
        count, labels = connected_components(
            tree.sparse_distance_matrix(tree, 1.8), directed=False
        )
        primary = []
        stray = []
        for i in range(count):
            members = np.flatnonzero(close)[labels == i]
            if len(members) < 5:
                continue
            dims = np.ptp(points[members], axis=0)
            if dims.max() > w.max() * 1.1:
                continue
            dx, dy = local[ids[members]].mean(0)
            if abs(dx) < 0.52 and abs(dy) < 0.95 and dims[0] > 0.24 * w[0]:
                primary.append(members)
            elif (
                0.65 < dx * side < 1.55
                and -2.25 < dy < -0.65
                and dims[1] > 1.15 * dims[0]
            ):
                stray.append(members)
        if len(primary) != 1 or len(stray) != 1:
            return rgb
        own = primary[0]
        bad = stray[0]
        if len(bad) > len(own):
            return rgb
        distances = cKDTree(points[bad]).query(points)[0]
        # Copy only nearby skin-colored surface samples from the same temple.
        valid = (
            (distances > 1.9) & (distances < 5.5) & (colors.mean(1) > dark.mean() + 36)
        )
        valid[own] = False
        if valid.sum() < 8:
            return rgb
        donors = np.median(colors[valid], axis=0)
        valid &= np.abs(colors - donors).max(1) < 35
        if valid.sum() < 6:
            return rgb
        edit = distances < 1.85
        if edit[own].any():
            return rgb
        nearest = cKDTree(points[valid]).query(points[edit], k=5)[1]
        planned.append((ids[edit], np.median(colors[valid][nearest], axis=1)))
    output = rgb.copy()
    for ids, replacement in planned:
        output[ids] = replacement
    return output
