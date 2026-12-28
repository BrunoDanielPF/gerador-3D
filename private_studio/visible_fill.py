"""Recover missing texels by rasterizing the visible surface from each camera."""

import numpy as np
import cv2
from app.texturing import SurfaceRenderer
from .silhouette import align


def accumulate(ids, colors, size):
    """One mean and a confidence per visible texel. Reject mixed pixels near edges."""
    count = np.bincount(ids, minlength=size)
    denom = np.maximum(count, 1)
    rgb = np.asarray(colors, dtype=float)
    mean = np.stack(
        [np.bincount(ids, channel, minlength=size) / denom for channel in rgb.T], axis=1
    )
    spread = np.bincount(ids, ((rgb - mean[ids]) ** 2).mean(1), minlength=size) / denom
    return mean, np.minimum(count, 16) * (spread < 18**2)


def consensus(colors, weights):
    """Choose a measured view with strongest local support instead of blending motifs."""
    if len(weights) != 8 or colors.shape != (*weights.shape, 3):
        raise ValueError("Expected eight color views")
    score = np.zeros_like(weights, dtype=float)
    for i, color in enumerate(colors):
        for j, other in enumerate(colors):
            score[i] += weights[j] * (np.max(np.abs(other - color), axis=1) <= 32)
    score[weights == 0] = 0
    best = (score + weights * 0.01).argmax(0)
    cols = np.arange(len(best))
    support = score[best, cols]
    use = (support >= 2) & (support > weights.sum(0) * 0.6)
    return colors[best, cols], use


def visible_fill(mesh, folder, holes):
    size = len(holes)
    idx = np.full(holes.shape, -1, dtype=np.int32)
    n = int(holes.sum())
    idx[holes] = np.arange(n)
    colors = []
    weights = []
    renderer = SurfaceRenderer(mesh, uv_pass=True)
    try:
        for matrix, ref in align(mesh, folder, 768).values():
            coords = renderer.render(matrix, len(ref), positions=True)
            valid = (coords[:, :, 3] > 0.5) & (ref[:, :, 3] > 245)
            valid = cv2.erode(valid.astype("uint8"), np.ones((3, 3), "uint8")) > 0
            uv = coords[valid, :2]
            x, y = np.floor(uv * size).astype(int).clip(0, size - 1).T
            ids = idx[y, x]
            keep = ids >= 0
            mean, weight = accumulate(ids[keep], ref[valid, :3][keep], n)
            colors.append(mean.astype("f"))
            weights.append(weight)
    finally:
        renderer.close()
    return consensus(np.stack(colors), np.stack(weights))
