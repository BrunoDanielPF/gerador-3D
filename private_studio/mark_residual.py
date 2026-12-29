"""Backproject small-feature residuals onto existing UVs, without moving vertices."""

import numpy as np
import cv2
from PIL import Image
from app.texturing import SurfaceRenderer
from .mark_owner import marks, tiny_pairs
from .parallel_guard import check_marks


def support(ref):
    region = np.zeros(ref.shape[:2], np.uint8)
    for center, size, _ in marks(ref) + [
        spot for pair in tiny_pairs(ref) for spot in pair
    ]:
        x, y = np.rint(center).astype(int)
        w, h = np.maximum(size, 5)
        region[max(0, y - h) : y + h, max(0, x - w) : x + w] = 1
    return region.astype(bool)


def rays(mesh, cameras):
    renderer = SurfaceRenderer(mesh, uv_pass=True)
    try:
        for role, (im, _, matrix) in cameras.items():
            ref = np.asarray(im)
            region = support(ref)
            coords = renderer.render(matrix, 512, positions=True)
            yield role, ref, region, coords
    finally:
        renderer.close()


def tap(uv, n):
    xy = uv * n - 0.5
    ix = np.floor(xy).astype(int)
    x, y = (xy - ix).T
    key = ix[:, 1] * n + ix[:, 0]
    return (key[:, None] + [0, 1, n, n + 1]).ravel(), np.stack(
        ((1 - x) * (1 - y), x * (1 - y), (1 - x) * y, x * y), 1
    ).ravel()


def corrections(samples, n):
    # Restrict updates to texels seen in a marked patch. Other angles vote too.
    keys = np.zeros(n * n, bool)
    obs = []
    for role, ref, region, coords in samples:
        valid = (ref[:, :, 3] > 235) & (coords[:, :, 3] > 0.5)
        valid = cv2.erode(valid.astype("uint8"), np.ones((7, 7), "uint8")) > 0
        uv = coords[:, :, :2]
        valid &= ((uv >= 0.5 / n) & (uv < 1 - 0.5 / n)).all(2)
        ids, weights = tap(uv[valid & region], n)
        keys[ids[weights > 0.01]] = True
        obs.append((uv[valid], ref[valid, :3].astype("f")))
    select = np.flatnonzero(keys)
    if not len(select):
        return select, None
    lookup = np.full(n * n, -1, np.int32)
    lookup[select] = np.arange(len(select))
    votes = []
    for uv, target in obs:
        ids, w = tap(uv, n)
        keep = keys[ids] & (w > 0.01)
        if not keep.any():
            continue
        idx = lookup[ids[keep]]
        w = w[keep]
        votes.append((uv, target, idx, w, np.flatnonzero(keep) // 4))
    return select, votes


def variants(mesh, cameras):
    if len(cameras) != 8:
        raise ValueError("Expected eight views")
    old = mesh.visual.material.baseColorTexture.convert("RGB")
    if old.width != old.height:
        raise ValueError("Expected square texture")
    samples = list(rays(mesh, cameras))
    select, votes = corrections(samples, old.width)
    if votes is None:
        return {}, {}
    base = np.asarray(old)[::-1].astype("f")
    deltas = []
    masses = []
    for uv, target, idx, w, rows in votes:
        # Bilinear forward projection and weighted adjoint on each view.
        xy = uv * old.width - 0.5
        x, y = np.floor(xy).astype(int).T
        u, v = (xy - np.stack([x, y], axis=1)).T
        predicted = (base[y, x] * (1 - u[:, None]) + base[y, x + 1] * u[:, None]) * (
            1 - v[:, None]
        ) + (base[y + 1, x] * (1 - u[:, None]) + base[y + 1, x + 1] * u[:, None]) * v[
            :, None
        ]
        residual = target - predicted
        mass = np.bincount(idx, w, minlength=len(select))
        change = np.stack(
            [np.bincount(idx, w * r[rows], minlength=len(select)) for r in residual.T],
            1,
        )
        deltas.append(change / np.maximum(mass[:, None], 1e-6))
        masses.append(mass)
    weights = np.asarray(masses)[:, :, None]
    deltas = np.array(deltas)
    avg = (deltas * weights).sum(0) / weights.sum(0)
    agree = (((deltas * avg[None]) >= 0) | (weights < 0.02)).all(0)
    results = {}
    stats = {}
    for mode, delta in [("mean", avg), ("consensus", avg * agree)]:
        pixels = base.copy()
        pixels.reshape(-1, 3)[select] += np.clip(0.65 * delta, -60, 60)
        new = Image.fromarray(np.rint(pixels[::-1]).clip(0, 255).astype("uint8"))
        results[mode] = new
        stats[mode] = {
            role: check_marks(ref, coords, [old, new])
            for role, ref, region, coords in samples
            if region.any()
        }
    return results, stats


def dark_features(ref):
    # Relative darkness catches large or elongated features omitted by compact marks.
    valid = ref[:, :, 3] > 235
    result = np.zeros_like(valid)
    if not valid.any():
        return result
    y, x = np.nonzero(valid)
    unit = max(np.ptp(y), np.ptp(x))
    light = cv2.cvtColor(ref, cv2.COLOR_RGBA2GRAY)
    threshold = np.percentile(light[valid], 80) * 0.57
    binary = valid & (light < threshold)
    count, labels, stats, centers = cv2.connectedComponentsWithStats(
        binary.astype("uint8")
    )
    inside = cv2.erode(valid.astype("uint8"), np.ones((7, 7), "uint8"))
    for i in range(1, count):
        _, _, w, h, area = stats[i]
        if not (
            0.0009 * unit**2 <= area <= 0.08 * unit**2
            and min(w, h) >= 0.02 * unit
            and max(w, h) <= 0.44 * unit
        ):
            continue
        if (
            centers[i, 1] > y.min() + 0.8 * np.ptp(y)
            or abs(centers[i, 0] - (x.min() + x.max()) / 2) > 0.36 * unit
        ):
            continue
        if inside[labels == i].mean() > 0.97:
            result[labels == i] = True
    return result


def frontal(mesh, cameras, *, wide=False, restrict=False, plan=None):
    from .mark_owner import sample
    from app.texturing import rasterize_uv
    from scipy.ndimage import distance_transform_edt

    image, _, matrix = cameras["front"]
    ref = np.asarray(image)
    mask = support(ref) | dark_features(ref)
    if not mask.any():
        return {}, {}
    # Keep the surrounding region continuous across material and UV seams.
    distance = distance_transform_edt(~mask)
    old = mesh.visual.material.baseColorTexture.convert("RGB")
    pos, _ = rasterize_uv(
        mesh, mesh.faces, mesh.visual.uv, np.arange(len(mesh.vertices)), old.width
    )
    surface = pos[:, :, 3] > 0.5
    points = pos[surface, :3]
    xy = (points @ matrix[:2, :3].T + matrix[:2, 3]) * [256, -256] + 255.5
    x, y = np.rint(xy).astype(int).clip(0, 511).T
    renderer = SurfaceRenderer(mesh)
    try:
        visible = renderer.render(matrix, 512, positions=True)
        depth = visible[y, x]
    finally:
        renderer.close()
    gap = np.linalg.norm(depth[:, :3] - points, axis=1) / mesh.extents.max()
    eligible = (ref[y, x, 3] > 245) & (depth[:, 3] > 0.5)
    alpha = (
        np.clip(((60 if wide else 24) - distance[y, x]) / 16, 0, 1)
        * eligible
        * np.clip((0.035 - gap) / 0.016, 0, 1)
    )
    if restrict:
        from .head_envelope import envelope

        weight = envelope(points, xy, ref, matrix, visible, plan)
        if weight is None:
            return {}, {}
        alpha *= weight
    chosen = alpha > 0
    if not chosen.any():
        return {}, {}
    tex = np.asarray(old)[::-1].copy()
    target = sample(ref, xy[chosen])
    rgb = tex[surface].astype(float)
    rgb[chosen] += alpha[chosen, None] * (target - rgb[chosen])
    tex[surface] = rgb.round().clip(0, 255).astype("uint8")
    dist, nearest = distance_transform_edt(~surface, return_indices=True)
    active = np.zeros_like(surface)
    active[surface] = chosen
    pad = (dist > 0) & (dist <= 8) & active[tuple(nearest)]
    tex[pad] = tex[nearest[0, pad], nearest[1, pad]]
    new = Image.fromarray(tex[::-1])
    return {"front": new}, {
        "front": {
            role: check_marks(frame, coords, [old, new])
            for role, frame, region, coords in rays(mesh, cameras)
            if region.any()
        }
    }
