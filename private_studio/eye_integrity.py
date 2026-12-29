"""Compare bright marks and unsupported ridges in the interior of an eye."""

import cv2
import numpy as np


def crop(frame, center, size):
    # Normalized coordinates make the same tests applicable at all LODs.
    extent = np.asarray(size, float)
    if extent.shape != (2,) or not np.isfinite(extent).all() or extent.min() < 10:
        raise ValueError("Invalid eye bounds")
    y, x = np.indices((180, 180), dtype="f")
    grid = np.stack([x, y], axis=2)
    src = (grid - 89.5) * extent / 100 + center
    return cv2.remap(frame, src.astype("f"), None, cv2.INTER_LINEAR)


def signals(frame):
    gray = frame[:, :, :3].astype("f").mean(2)
    y, x = np.indices(gray.shape)
    valid = frame[:, :, 3] > 220
    core = (x - 90) ** 2 + (y - 90) ** 2 < 42**2
    if not valid[core].all():
        return
    # Ignore the surrounding skin, even if it is as bright as the glints.
    floor = np.percentile(gray[core], 15)
    bright = (gray > floor + 77) & valid
    _, labels, stats, centers = cv2.connectedComponentsWithStats(bright.astype("uint8"))
    marks = []
    for i, ((left, top, w, h, area), center) in enumerate(
        zip(stats[1:], centers[1:], strict=True), 1
    ):
        if not 36 <= area <= 1600 or min(w, h) < 5 or np.linalg.norm(center - 90) > 82:
            continue
        if min(left, top, 180 - left - w, 180 - top - h) <= 1:
            continue
        ring = (
            (cv2.dilate((labels == i).astype("uint8"), np.ones((11, 11), "uint8")) > 0)
            & ~bright
            & valid
        )
        if ring.sum() < 30 or np.median(gray[ring]) > floor + 51:
            continue
        marks.append((int(area), center))
    # Look for a continuous contrast boundary through the dark interior.
    smooth = cv2.GaussianBlur(gray, (5, 5), 0.95)
    gx = cv2.Sobel(smooth, -1, 1, 0) / 4
    gy = cv2.Sobel(smooth, -1, 0, 1) / 4
    edge = (np.hypot(gx, gy) > 8) & core
    return marks, edge, bright


def evaluate(reference, image):
    a, b = signals(reference), signals(image)
    if a is None or b is None:
        return dict(status="unavailable", passed=False)
    ref_marks, ref_edge, ref_light = a
    marks, edge, light = b
    threshold = max(55, 0.36 * max((m[0] for m in ref_marks), default=0))

    def count(items):
        return sum(area >= threshold for area, _ in items)

    unsupported = edge & (
        cv2.dilate(
            (ref_edge | ref_light | light).astype("uint8"), np.ones((11, 11), "uint8")
        )
        == 0
    )
    _, _, stats, _ = cv2.connectedComponentsWithStats(unsupported.astype("uint8"))
    longest = int(stats[1:, 2:4].max(initial=0))
    extra = count(marks) > count(ref_marks)
    missing = count(marks) < count(ref_marks)
    seam = longest >= 30
    return dict(
        status="measured",
        expected=count(ref_marks),
        observed=count(marks),
        extra=extra,
        span=longest,
        seam=seam,
        missing=missing,
        passed=not (extra or missing or seam),
    )
