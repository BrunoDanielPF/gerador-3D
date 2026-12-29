"""Experimental cavity ownership for paired recessed markings."""

import cv2
import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt
from scipy.spatial import ConvexHull, cKDTree
from app.texturing import rasterize_uv
from .silhouette import align


def paired(ref):
    valid = ref[:, :, 3] > 240
    if valid.sum() < 100:
        return
    rows = np.flatnonzero(valid.any(1))
    cutoff = rows.min() + 0.65 * np.ptp(rows)
    gray = ref[:, :, :3].mean(2)
    cut = cv2.threshold(gray[valid].astype("uint8"), 0, 255, cv2.THRESH_OTSU)[0]
    mask = valid & (gray <= cut)
    _, labels, stats, _ = cv2.connectedComponentsWithStats(mask.astype("uint8"))
    candidates = []
    for i, (x, y, w, h, area) in enumerate(stats[1:], 1):
        if (
            y + h / 2 > cutoff
            or min(w, h) < 18
            or not 0.45 < w / h < 1.7
            or area < 0.48 * w * h
        ):
            continue
        candidates.append((np.array([x + w / 2, y + h / 2]), np.array([w, h]), i))
    pairs = []
    for a, u, i in candidates:
        for b, v, j in candidates:
            span = b[0] - a[0]
            if not (
                a[0] < 256 < b[0]
                and abs(a[0] + b[0] - 512) < 0.12 * span
                and abs(a[1] - b[1]) < 0.09 * span
                and 1.4 * max(u[0], v[0]) < span < 4 * min(u[0], v[0])
                and np.minimum(u / v, v / u).min() > 0.72
            ):
                continue
            pairs.append(((a, u, i), (b, v, j)))
    if len(pairs) == 1:
        return pairs[0], labels, cut


def connected(points, gap, central, peak, extent):
    """Keep the recess supported by the largest number of central samples."""
    from scipy.ndimage import label

    ids = np.flatnonzero(gap > 0.3 * peak)
    grid = np.floor((points[ids] - points[ids].min(0)) / (extent * 0.009)).astype(int)
    cells = np.zeros(tuple(grid.max(0) + 1), bool)
    cells[tuple(grid.T)] = True
    labels, _ = label(cells, structure=np.ones((3, 3, 3)))
    groups = labels[tuple(grid.T)]
    winner = np.bincount(groups[central[ids]]).argmax()
    core = points[ids[groups == winner]]
    return cKDTree(core).query(points)[0] < 0.015 * extent


def depth(vertices, points):
    planes = ConvexHull(vertices).equations.astype("f")
    result = np.empty(len(points))
    for i in range(0, len(points), 2048):
        sl = slice(i, i + 2048)
        result[sl] = -(points[sl] @ planes[:, :3].T + planes[:, 3]).max(1)
    return result


def repair(mesh, folder, texture, *, feather=False):
    matrix, ref = align(mesh, folder, 512)["front"]
    match = paired(ref)
    if match is None:
        return texture, dict(reason="pair")
    pair, labels, cut = match
    size = texture.width
    tex = np.array(texture.convert("RGB"))[::-1]
    pos, _ = rasterize_uv(
        mesh, mesh.faces, mesh.visual.uv, np.arange(len(mesh.vertices)), size
    )
    surface = pos[:, :, 3] > 0.5
    points = pos[surface, :3]
    uv = (points @ matrix[:2, :3].T + matrix[:2, 3]) * [256, -256] + 255.5
    extent = mesh.extents.max()
    rgb = tex[surface]
    gray = rgb.mean(1)
    revised = rgb.copy()
    info = []
    for center, wh, i in pair:
        local = (uv - center) / wh
        ids = np.flatnonzero(
            (np.abs(local) < [1.02, 0.68]).all(1)
            & (points[:, 2] > mesh.bounds[:, 2].mean() + 0.05 * extent)
        )
        if len(ids) < 64:
            return texture, dict(reason="support")
        gap = depth(mesh.vertices, points[ids]) / extent
        inn = (np.abs(local[ids]) < 0.4).all(1)
        if inn.sum() < 32:
            return texture, dict(reason="center")
        peak = np.quantile(gap[inn], 0.8)
        if peak < 0.035 or np.mean(gap[inn] > 0.4 * peak) < 0.48:
            return texture, dict(reason="relief", peak=float(peak))
        inside = connected(points[ids], gap, inn, peak, extent)
        eye = inside & (gray[ids] < cut - 4)
        skin = ~inside & (gap < 0.15 * peak) & (gray[ids] > cut + 12)
        if min(eye.sum(), skin.sum()) < 32:
            return texture, dict(reason="color")
        # Require agreement with the reference on both sides of the material boundary.
        target = ref[labels == i, :3].mean()
        if abs(gray[ids[eye]].mean() - target) > 20:
            return texture, dict(reason="mismatch")
        stray = (~inside) & (gray[ids] < cut + 8)
        if stray.sum() < 0.05 * eye.sum():
            return texture, dict(reason="no satellite")
        for bad, donors in [(stray, skin), (inside & (gray[ids] >= cut - 4), eye)]:
            dest = ids[bad]
            src = ids[donors]
            dist, index = cKDTree(points[src]).query(points[dest], k=min(96, len(src)))
            if len(dest) and dist[:, 0].max() > 0.15 * extent:
                return texture, dict(reason="distance")
            weights = 1 / (dist**2 + (0.012 * extent) ** 2)
            revised[dest] = np.rint(
                np.einsum("ij,ijk->ik", weights, rgb[src[index]])
                / weights.sum(1)[:, None]
            ).astype("uint8")
        # Match the reference brightness without moving the boundary.
        core_ids = ids[inside]
        delta = target - revised[core_ids].mean()
        revised[core_ids] = (
            np.clip(revised[core_ids].astype(float) + delta, 0, 255)
            .round()
            .astype("uint8")
        )
        if feather:
            # Ramp from skin to shadow in object space on the rim of this recess.
            alpha = np.clip((gap[inside] / peak - 0.18) / 0.43, 0, 1)
            rim = core_ids[alpha < 1]
            if len(rim):
                donors = ids[skin]
                dist, idx = cKDTree(points[donors]).query(points[rim], k=32)
                if dist[:, 0].max() > 0.15 * extent:
                    return texture, dict(reason="rim distance")
                t = alpha[alpha < 1, None]
                adjacent = rgb[donors[idx]].mean(1)
                revised[rim] = np.rint(revised[rim] * t + adjacent * (1 - t)).astype(
                    "uint8"
                )
        info.append(dict(peak=float(peak), stray=int(stray.sum()), eye=int(eye.sum())))
    tex[surface] = revised
    changed = np.zeros_like(surface)
    changed[surface] = (revised != rgb).any(1)
    distance, indices = distance_transform_edt(~surface, return_indices=True)
    border = (~surface) & (distance <= 8) & changed[tuple(indices)]
    tex[border] = tex[indices[0, border], indices[1, border]]
    return Image.fromarray(tex[::-1]), dict(
        reason="applied", regions=info, changed=int(changed.sum())
    )
