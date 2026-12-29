"""Infer a conservative head envelope from the arm span and the visible 3D neck."""

import numpy as np
from scipy.ndimage import median_filter


def shoulders(frame):
    valid = frame[:, :, 3] > 200
    y, x = np.nonzero(valid)
    if not len(y) or np.ptp(y) < 96:
        return None
    top = int(y.min())
    height = int(np.ptp(y))
    center = (x.min() + x.max()) * 0.5
    widths = []
    centers = []
    for row in valid[top : top + height]:
        runs = np.flatnonzero(np.diff(np.r_[False, row, False])).reshape(-1, 2)
        if not len(runs):
            widths.append(0)
            centers.append(center)
            continue
        a, b = max(
            runs, key=lambda pair: pair[1] - pair[0] - 0.4 * abs(pair.mean() - center)
        )
        widths.append((b - a) / height)
        centers.append((a + b - 1) / 2)
    widths = median_filter(np.array(widths), size=5)
    step = max(3, round(height * 0.04))
    for row in reversed(range(round(0.24 * height), round(0.64 * height))):
        prior = widths[row - step : row]
        upper = widths[row - 3 * step : row]
        lower = widths[row : row + step]
        width = np.median(upper)
        if (
            np.percentile(upper, 20) < 0.58 * width
            or not 0.12 <= width <= 0.55
            or np.min(prior) < 0.09
        ):
            continue
        if (
            np.min(lower) < max(0.42, 1.4 * width, width + 0.15)
            or np.median(prior) > 1.09 * width
        ):
            continue
        return dict(
            row=int(top + row),
            height=height,
            center=float(np.median(centers[row - 3 * step : row])),
            width=float(height * width),
            fraction=row / height,
        )
    return None


def transfer(source, target):
    """Carry the principal crop to another LOD of the same asset."""
    from app.regional_projection import grid
    import cv2

    plan = shoulders(source)
    if not plan:
        return None
    a, b = (im[:, :, 3] > 200 for im in (source, target))
    if b.sum() < 100:
        return None
    center, scale = grid(a)
    other, width = grid(b)
    factor = width / scale
    if not 0.9 <= factor <= 1.1:
        return None
    offset = other - factor * center
    warped = (
        cv2.warpAffine(
            a.astype("uint8"),
            np.column_stack((np.eye(2) * factor, offset)),
            (512, 512),
            flags=cv2.INTER_NEAREST,
        )
        > 0
    )
    if (warped & b).sum() < 0.97 * (warped | b).sum():
        return None
    return dict(
        plan,
        row=float(plan["row"] * factor + offset[1]),
        center=float(plan["center"] * factor + offset[0]),
        width=float(plan["width"] * factor),
        height=float(plan["height"] * factor),
    )


def envelope(points, xy, ref, matrix, visible, plan=None):
    if plan is None:
        plan = shoulders(ref)
    if not plan:
        return None
    y = plan["row"]
    x = plan["center"]
    h = plan["height"]
    # Estimate the vertical cut in world space at the central neck surface.
    rows, cols = np.indices(visible.shape[:2])
    neck = (
        (np.abs(cols - x) < 0.055 * h)
        & (np.abs(rows - y) < 0.018 * h)
        & (visible[:, :, 3] > 0.5)
    )
    if neck.sum() < 20:
        return None
    cutoff = float(np.median(visible[neck, 1]))
    vertical = points[:, 1]
    span = np.ptp(vertical)
    if not span > 0 or abs((vertical.max() - cutoff) / span - plan["fraction"]) > 0.10:
        return None
    radius = min(0.30 * h, plan["width"] * 0.70)
    # Constrain both the 3D surface and the projected sample near the shoulder.
    side = radius - np.abs(xy[:, 0] - x)
    margin = np.minimum.reduce(
        [side, y - xy[:, 1], (vertical - cutoff) * np.linalg.norm(matrix[1, :3]) * 256]
    )
    weight = np.clip(margin / (0.037 * h), 0, 1)
    return weight
