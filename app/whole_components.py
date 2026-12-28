"""Fuse instance masks across views and reconstruct whole surfaces from their support."""

import numpy as np
from scipy import ndimage as ndi
from .component_depth import project
from .residual_volume import hull


def instances(records, masks, frames):
    """Keep the more confident label when the detector names a region twice."""
    groups = {}
    for r, boxes in records.items():
        taken = []
        fy = np.nonzero(frames[r][:, :, 3] > 127)[0]
        if not len(fy):
            continue
        for i, (label, confidence, box) in sorted(
            enumerate(boxes), key=lambda pair: -pair[1][1]
        ):
            key = f"{r}_{i}"
            if key not in masks:
                continue
            mask = masks[key]
            y, x = np.nonzero(mask)
            if not len(y):
                continue
            height = max(1, np.ptp(fy))
            center = (y.mean() - fy.min()) / height
            ratio = np.ptp(x) / max(1, np.ptp(y))
            if label == "wheel":
                if (
                    center < 0.66
                    or (y.max() - fy.min()) / height < 0.84
                    or not 0.25 < ratio < 1.4
                    or mask.sum() > 0.20 * len(fy)
                ):
                    continue
            elif label == "ear":
                if center > 0.35 or mask.sum() > 0.15 * len(fy):
                    continue
            elif label == "wing" and center < 0.3:
                continue
            elif label == "handlebar" and confidence < 0.46:
                continue
            elif label == "headlight" and center < 0.53:
                continue
            elif label == "antenna" and center > 0.27:
                continue
            elif confidence < 0.32:
                continue
            if any(
                np.sum(mask & other) > 0.7 * np.sum(mask | other) for other in taken
            ):
                continue
            taken.append(mask)
            groups.setdefault(label, {}).setdefault(r, []).append(mask)
    confident = sum(
        any(label == "wheel" and score >= 0.35 for label, score, _ in records[r])
        for r in groups.get("wheel", {})
    )
    if confident < 3 or sum(len(v) > 1 for v in groups.get("wheel", {}).values()) < 2:
        groups.pop("wheel", None)
    return {label: views for label, views in groups.items() if len(views) >= 3}


def lookup(points, matrix, size):
    xy = project(points, matrix, size)
    x, y = xy.astype(int).clip(0, size - 1).T
    return y, x, ((xy >= 0) & (xy < size)).all(1)


def reconstruct(mesh, cameras, refs, groups, resolution=100):
    """3D voting on full object masks, without pre-existing part identifiers."""
    if set(cameras) != set(refs) or len(refs) != 8:
        raise ValueError("Expected eight aligned references")
    pitch = mesh.extents.max() / resolution
    origin = mesh.bounds[0] - pitch * 8
    shape = np.ceil(mesh.extents / pitch).astype(int) + 17
    grid = np.indices(shape, dtype=np.int16).reshape(3, -1).T
    xyz = origin + grid * pitch
    votes = np.zeros(len(grid), np.uint8)
    for r, (_, m) in cameras.items():
        y, x, valid = lookup(xyz, m, len(refs[r]))
        votes += valid & (refs[r][y, x, 3] > 127)
    grid = grid[votes >= 7]
    xyz = origin + grid * pitch
    rays = np.array(
        [cam["position"] for cam, m in cameras.values()]
    ) - mesh.bounds.mean(0)
    rays /= np.linalg.norm(rays, axis=1, keepdims=True)
    rays = dict(zip(cameras, rays))
    uv = {r: lookup(xyz, m, len(refs[r])) for r, (_, m) in cameras.items()}
    for label, views in groups.items():
        hit = []
        for r, masks in views.items():
            y, x, valid = uv[r]
            hit.append(np.logical_or.reduce(masks)[y, x] & valid)
        hit = np.array(hit)
        strength = hit.sum(0)
        # Separate adjacent left/right instances at the strongest consensus level.
        for threshold in sorted(
            {max(3, int(strength.max()) - 1), int(strength.max())}, reverse=True
        ):
            if threshold < 3:
                continue
            field = np.zeros(shape, bool)
            field[tuple(grid[strength >= threshold].T)] = True
            components, n = ndi.label(field)
            indices = components[tuple(grid.T)]
            for j in np.argsort(-np.bincount(indices)[1:])[:6] + 1:
                idx = indices == j
                if idx.sum() < 32:
                    continue
                active = [r for r, p in zip(views, hit[:, idx].mean(1)) if p > 0.35]
                if len(active) < 3:
                    continue
                axes = np.array([rays[r] for r in active])
                if np.abs(axes @ axes.T).min() > 0.8:
                    continue
                lo = grid[idx].min(0)
                hi = grid[idx].max(0) + 1
                field_local = components[tuple(map(slice, lo, hi))] == j
                part = hull(
                    ndi.binary_fill_holes(field_local), origin + lo * pitch, pitch
                )
                if part is None:
                    continue
                samples = []
                matched = {}
                for r in active:
                    y, x, valid = uv[r]
                    mask = max(views[r], key=lambda a: a[y[idx], x[idx]].sum())
                    use = valid[idx] & mask[y[idx], x[idx]]
                    samples.append(refs[r][y[idx][use], x[idx][use], :3])
                    matched[r] = mask
                part.visual.vertex_colors = np.uint8(
                    np.median(np.vstack(samples), axis=0)
                )
                yield label, part, matched


def fuse_atlas(uv_samples, pixels, shape):
    """Vote once per camera and texel. Discard ambiguous labels and high colour spread."""
    width = shape[1]
    entries = []
    for view, (coords, samples) in enumerate(zip(uv_samples, pixels, strict=True)):
        x, y = np.floor(coords * [width, shape[0]]).astype(int).T
        index = (
            np.clip(x, 0, width - 1)
            + (shape[0] - 1 - np.clip(y, 0, shape[0] - 1)) * width
        )
        entries.append(np.column_stack((index, np.full(len(index), view), samples)))
    if not entries:
        return np.array([], int), np.empty((0, 3))
    table = np.vstack(entries)
    # Reduce all pixels that hit the same texel in the same view.
    pairs, inv = np.unique(table[:, :2], axis=0, return_inverse=True)
    inv = inv.ravel()
    avg = np.zeros((len(pairs), 3))
    np.add.at(avg, inv, table[:, 2:5])
    avg /= np.bincount(inv)[:, None]
    ids, rev, count = np.unique(
        pairs[:, 0].astype(int), return_inverse=True, return_counts=True
    )
    rev = rev.ravel()
    means = np.zeros((len(ids), 3))
    np.add.at(means, rev, avg)
    means /= count[:, None]
    reject = np.zeros(len(ids), bool)
    reject[rev[np.abs(avg - means[rev]).max(1) > 28]] = True
    keep = (count >= 2) & ~reject
    return ids[keep], means[keep]
