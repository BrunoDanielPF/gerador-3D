"""Match dark strokes independently of color and penalize extra visible copies."""

import cv2
import numpy as np
from scipy.optimize import linear_sum_assignment


def ink(frame):
    gray = cv2.cvtColor(frame, cv2.COLOR_RGBA2GRAY).astype("f")
    return np.clip((125 - gray) / 75, 0, 1) * (frame[:, :, 3] > 200)


def match(ref, frame, boxes):
    source = ink(ref)
    candidate = ink(frame)
    size = np.max(boxes[:, 2:], axis=1)
    centers = boxes[:, :2] + boxes[:, 2:] * 0.5
    detected = []
    for (x, y, w, h), s in zip(boxes, size):
        pad = int(np.ceil(s * 0.28))
        x0, y0 = np.maximum(0, np.floor([x, y]).astype(int) - pad)
        x1, y1 = np.ceil([x + w, y + h]).astype(int) + pad
        patch = source[y0:y1, x0:x1]
        if patch.sum() < 3:
            return None
        a, b = np.maximum(0, [x0 - int(2 * s), y0 - int(1.3 * s)])
        roi = candidate[b : y1 + int(1.3 * s), a : x1 + int(2 * s)]
        for ratio in (0.75, 1.0, 1.25):
            kernel = cv2.resize(patch, None, fx=ratio, fy=1.0)
            if np.any(np.array(kernel.shape) > roi.shape):
                continue
            product = cv2.matchTemplate(roi, kernel, cv2.TM_CCORR)
            energy = cv2.matchTemplate(roi**2, np.ones_like(kernel), cv2.TM_CCORR)
            hits = 2 * product / (energy + np.sum(kernel**2) + 1e-5)
            yy, xx = np.nonzero(
                (hits >= 0.78) & (hits == cv2.dilate(hits, np.ones((5, 5), np.uint8)))
            )
            for r, c in zip(yy, xx):
                detected.append(
                    (
                        float(hits[r, c]),
                        np.array(
                            [a + c + kernel.shape[1] / 2, b + r + kernel.shape[0] / 2]
                        ),
                    )
                )
    kept = []
    for _, pt in sorted(detected, key=lambda d: -d[0]):
        if all(np.linalg.norm(pt - p) > 0.65 * np.median(size) for p in kept):
            kept.append(pt)
    distances = (
        np.linalg.norm(centers[:, None, :] - np.array(kept).reshape(1, -1, 2), axis=2)
        / size[:, None]
    )
    i, j = linear_sum_assignment(np.minimum(distances, 1.5))
    hits = int((distances[i, j] <= 1.25).sum())
    return dict(
        expected=len(boxes),
        detected=len(kept),
        missing=len(boxes) - hits,
        extra=len(kept) - hits,
    )


def preserves(reference, before, after):
    if not reference or reference["missing"] or reference["extra"]:
        return True
    return bool(
        before
        and after
        and after["missing"] <= before["missing"]
        and after["extra"] <= before["extra"]
    )


def check(ref, coords, textures, features, transform):
    scale, offset = transform
    boxes = np.array([f["box"] for f in features]) * scale
    boxes[:, :2] += offset
    reference = match(ref, ref, boxes)
    comparisons = []
    for tex in textures:
        uv = coords[:, :, :2] * [tex.width, tex.height] - 0.5
        rgb = cv2.remap(np.asarray(tex)[::-1], uv.astype("f"), None, cv2.INTER_LINEAR)
        frame = np.dstack([rgb, ((coords[:, :, 3] > 0.5) * 255).astype("uint8")])
        comparisons.append(match(ref, frame, boxes))
    return preserves(reference, *comparisons), dict(
        reference=reference, before=comparisons[0], after=comparisons[1]
    )
