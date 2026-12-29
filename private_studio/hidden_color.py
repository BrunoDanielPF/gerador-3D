"""Estimate missing surface colors using coherent, well-facing observations."""

import numpy as np
from scipy.spatial import cKDTree


def fill(xyz, normals, rgb, weight, uniform, extent):
    if (
        not np.isfinite(extent)
        or extent <= 0
        or not np.isfinite(xyz).all()
        or not np.isfinite(normals).all()
    ):
        raise ValueError("Invalid geometry")
    seen = weight > 0
    if not seen.any():
        raise ValueError("No donors")
    out = rgb.copy()
    points = (xyz - xyz.min(0)) / extent
    # Search one well-supported donor per cell to bound work on large flat patches.
    cells = np.floor(points * 320).astype(np.int64)
    code = cells @ np.array([321**2, 321, 1])
    stable = uniform & (weight > 0.30)
    candidates = np.flatnonzero(stable if stable.sum() > 32 else seen)
    order = candidates[np.argsort(-weight[candidates], kind="stable")]
    donors = order[np.unique(code[order], return_index=True)[1]]
    target = np.flatnonzero(~seen)
    if not len(target):
        return out
    _, index, groups = np.unique(code[target], return_index=True, return_inverse=True)
    tree = cKDTree(points[donors])
    k = min(24, len(donors))
    for begin in range(0, len(target), 32768):
        region = slice(begin, begin + 32768)
        ids = target[region]
        keys, lookup = np.unique(groups.ravel()[region], return_inverse=True)
        _, near = tree.query(points[target[index[keys]]], k=k, workers=2)
        src = donors[near.reshape(len(keys), k)[lookup.ravel()]]
        distance = np.linalg.norm(points[src] - points[ids, None], axis=2)
        facing = np.einsum("ijk,ik->ij", normals[src], normals[ids]).clip(-1, 1)
        cost = distance + 0.034 * (1 - facing)
        rank = np.argsort(cost, axis=1)[:, : min(7, k)]
        votes = rgb[np.take_along_axis(src, rank, axis=1)]
        center = np.median(votes, axis=1)
        # Choose a measured sample. Do not invent a blend at a material boundary.
        scores = (
            np.take_along_axis(cost, rank, axis=1)
            + np.abs(votes - center[:, None]).mean(2) * 0.00035
        )
        out[ids] = votes[np.arange(len(ids)), scores.argmin(1)]
    return out


def consensus(xyz, normals, rgb, weight, uniform, extent):
    """Only replace uncertain samples when a local majority agrees."""
    seen = weight > 0
    if not seen.any() or not np.isfinite(extent) or extent <= 0:
        raise ValueError("No usable surface")
    out = rgb.copy()
    out[~seen] = rgb[seen][cKDTree(xyz[seen]).query(xyz[~seen], workers=2)[1]]
    points = (xyz - xyz.min(0)) / extent
    stable = np.flatnonzero(uniform & (weight > 0.42))
    code = np.floor(points * 150).astype("i") @ np.array([151**2, 151, 1])
    donors = stable[np.unique(code[stable], return_index=True)[1]]
    changed = np.zeros(len(rgb), bool)
    if len(donors) >= 64:
        tree = cKDTree(points[donors])
        target = np.flatnonzero(
            (~seen | (~uniform & (weight < 0.42))) & (normals[:, 1] > 0.78)
        )
        keys, index, lookup = np.unique(
            code[target], return_index=True, return_inverse=True
        )
        colors = np.zeros((len(keys), 3), np.uint8)
        accepted = np.zeros(len(keys), bool)
        for start in range(0, len(keys), 4096):
            sl = slice(start, start + 4096)
            distance, idx = tree.query(
                points[target[index[sl]]], k=min(160, len(donors)), workers=2
            )
            samples = rgb[donors[idx]]
            median = np.median(samples, axis=1)
            deviation = np.abs(samples - median[:, None]).max(2)
            close = distance < 0.064
            agree = (deviation < 36) & close
            accepted[sl] = (agree.sum(1) >= 24) & (agree.sum(1) >= 0.65 * close.sum(1))
            colors[sl] = samples[
                np.arange(len(samples)), (deviation + distance * 80).argmin(1)
            ]
        changed[target] = accepted[lookup.ravel()]
        out[target[changed[target]]] = colors[lookup.ravel()[changed[target]]]
    return out, changed


def supported_color(observations):
    """Vote on one 3D point, using only views with verified depth."""
    if not observations:
        raise ValueError("No cameras")
    out = np.empty_like(observations[0][0])
    for start in range(0, len(out), 16384):
        sl = slice(start, start + 16384)
        colors = np.stack([c[sl] for c, w in observations], axis=1)
        weights = np.stack([w[sl] for c, w in observations], axis=1)
        # Reward agreement between cameras without averaging away thin contours.
        cost = np.zeros_like(weights, dtype=np.float32)
        for j in range(colors.shape[1]):
            diff = np.abs(colors.astype(np.int16) - colors[:, j, None]).mean(2)
            cost[:, j] = (np.minimum(diff, 85) * weights).sum(1)
        cost += 12 * (1 - weights)
        cost[weights <= 0] = np.inf
        out[sl] = colors[np.arange(len(colors)), cost.argmin(1)]
    return out


def reject_isolated_dark(observations):
    """Challenge a dark stroke when another well-facing view sees a lighter surface."""
    out = supported_color(observations)
    peak = np.maximum.reduce([w for _, w in observations])
    threshold = np.maximum(0.32, 0.55 * peak)
    original = out.mean(1)
    chosen = np.zeros(len(out))
    for c, w in observations:
        take = (
            (w >= threshold)
            & (w > chosen)
            & (c.mean(1) > original + 24)
            & (original < 85)
        )
        out[take] = c[take]
        chosen[take] = w[take]
    return out
