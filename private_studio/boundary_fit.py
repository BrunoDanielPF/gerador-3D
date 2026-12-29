"""Bounded registration of reference silhouettes near the model boundary."""

import cv2
import numpy as np
from PIL import Image
from app.texturing import SurfaceRenderer


def field(mask, target, reach=18):
    """Map a model pixel to a source pixel along the local source normal."""
    if (
        mask.shape != target.shape
        or mask.ndim != 2
        or mask.dtype != bool
        or target.dtype != bool
    ):
        raise ValueError("Expected matching boolean masks")
    if not np.isfinite(reach) or reach < 1:
        raise ValueError("Invalid reach")
    zero = np.zeros((*mask.shape, 2), np.float32)
    if (
        not mask.any()
        or not target.any()
        or mask.all()
        or target.all()
        or np.array_equal(mask, target)
    ):
        return zero

    def distance(m):
        return cv2.distanceTransform(m.astype("uint8"), cv2.DIST_L2, 5)

    def signed(m):
        return distance(m) - distance(~m)

    src = signed(target)
    dst = signed(mask)

    def normal(d):
        y, x = np.gradient(cv2.GaussianBlur(d, (0, 0), 2))
        vec = np.stack((x, y), 2)
        return vec / np.maximum(np.linalg.norm(vec, axis=2, keepdims=True), 0.2)

    n = normal(src)
    diff = dst - src
    # Do not match opposing edges or bridge large disconnected regions.
    eligible = (
        (np.abs(dst) <= 2) & (np.abs(diff) <= reach) & ((normal(dst) * n).sum(2) > 0.8)
    )
    if not eligible.any():
        return zero

    def smooth(x):
        return cv2.GaussianBlur(x, (0, 0), reach * 0.5)

    weight = smooth(eligible.astype("f"))
    shift = smooth((diff * eligible)[:, :, None] * n) / np.maximum(
        weight[:, :, None], 0.055
    )
    fade = np.clip(1 - np.abs(dst) / (reach * 1.5), 0, 1)
    return shift * fade[:, :, None]


def register(mesh, cameras):
    renderer = SurfaceRenderer(mesh)
    adjusted = {}
    try:
        for role, (image, eye, matrix) in cameras.items():
            frame = np.asarray(image.convert("RGBA"))
            size = len(frame)
            depth = renderer.render(matrix, size, positions=True)
            offset = field(depth[:, :, 3] > 0.5, frame[:, :, 3] > 127)
            y, x = np.indices(frame.shape[:2], dtype="f")
            src = np.stack((x, y), 2) + offset
            moved = cv2.remap(frame, src, None, cv2.INTER_LINEAR)
            adjusted[role] = (Image.fromarray(moved), eye, matrix)
    finally:
        renderer.close()
    return adjusted
