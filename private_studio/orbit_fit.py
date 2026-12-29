"""Fit paired upper-face markings to registered orthographic renders."""

import cv2
import numpy as np
from .recess import paired


def candidates(frame, cut):
    mask = (frame[:, :, 3] > 240) & (frame[:, :, :3].mean(2) <= cut)
    _, _, stats, _ = cv2.connectedComponentsWithStats(mask.astype("uint8"))
    return [
        (np.array([x + w / 2, y + h / 2]), np.array([w, h], float))
        for x, y, w, h, n in stats[1:]
        if n > 0.32 * w * h and min(w, h) > 10
    ]


def match(options, center, wh):
    choices = []
    for c, w in options:
        ratio = w / wh
        if np.any(ratio < [0.33, 0.61]) or np.any(ratio > [1.8, 1.4]):
            continue
        offset = np.abs(c - center) / wh
        if np.any(offset > [0.58, 0.48]):
            continue
        choices.append(
            (np.linalg.norm(offset) + 0.32 * np.linalg.norm(np.log(ratio)), c, w)
        )
    choices.sort(key=lambda row: row[0])
    if not choices or len(choices) > 1 and choices[1][0] - choices[0][0] < 0.1:
        return
    return choices[0][1:]


def observations(ref, frames):
    pair = paired(cv2.resize(ref[0], (512, 512)))
    if pair is None:
        return
    features, _, cut = pair
    data = []
    for side, (center, wh, _) in enumerate(features):
        c, w = center * 1.5, wh * 1.5
        rows = []
        for view in [0, 7, 6] if side == 0 else [0, 1, 2]:
            if view == 0:
                target = (c, w)
            else:
                # Diagonal sees the near eye towards the middle, profile near the nose.
                expected = np.array(
                    [384 + (c[0] - 384) * (0.2 if view % 2 else -1), c[1]]
                )
                target = match(candidates(ref[view], cut), expected, w)
            if target is None:
                continue
            seen = match(candidates(frames[view], cut), *target)
            if seen is None:
                continue
            rows.append(
                dict(
                    view=view,
                    target=target[0].tolist(),
                    size=target[1].tolist(),
                    current=seen[0].tolist(),
                    span=seen[1].tolist(),
                )
            )
        if len(rows) < 2 or rows[0]["view"] != 0:
            return
        data.append(rows)
    return data


def fit(rows):
    offsets = []
    heights = []
    for side in rows:
        dy = np.array([r["current"][1] - r["target"][1] for r in side])
        if np.ptp(dy) > 12:
            return
        offsets.append(float(np.median(dy)))
        heights.extend([r["size"][1] / r["span"][1] for r in side])
    if abs(offsets[0] - offsets[1]) > 6:
        return
    shift = float(np.mean(offsets))
    if abs(shift) < 3 or abs(shift) > 40:
        return
    return shift, float(np.clip(np.median(heights), 0.9, 1.25))


def warp(vertices, bounds, rows, params, stretch=False):
    scale = 768 * 2.5 / 2.7 / np.linalg.norm(bounds[1] - bounds[0])
    center = bounds.mean(0)
    xyz = (vertices - center) * scale
    shift, ratio = params
    result = vertices.copy()
    offsets = []
    for side in rows:
        a = side[0]
        cx, cy = np.array(a["current"]) - 384
        w, h = a["span"]
        profile = next((r for r in side if r["view"] in [2, 6]), None)
        if profile:
            z = abs(profile["current"][0] - 384)
        else:
            z = abs(cx) - np.sign(cx) * (side[1]["current"][0] - 384) * np.sqrt(2)
        y = 0.14 * z - cy * np.sqrt(1 + 0.14**2)
        delta = xyz - [cx, y, z]
        # Smooth compact displacement, shared across UV splits.
        radius = np.linalg.norm(delta / [1.8 * w, 1.48 * h, 1.75 * w], axis=1)
        t = np.clip((radius - 0.38) / 0.62, 0, 1)
        influence = 1 - t * t * (3 - 2 * t)
        offsets.append(
            influence * (shift + (ratio - 1) * delta[:, 1] if stretch else shift)
        )
    result[:, 1] += (
        np.where(abs(offsets[0]) > abs(offsets[1]), offsets[0], offsets[1]) / scale
    )
    return result


def validate(before, after, faces):
    def vectors(points):
        a, b, c = points[faces].transpose(1, 0, 2)
        return np.cross(b - a, c - a)

    a, b = vectors(before), vectors(after)
    area = np.linalg.norm(a, axis=1)
    active = area > 1e-10
    changed = np.linalg.norm(b, axis=1)
    ratio = changed[active] / area[active]
    cosine = (a[active] * b[active]).sum(1) / np.maximum(
        1e-20, area[active] * changed[active]
    )
    if (
        not np.isfinite(after).all()
        or ratio.min() < 0.45
        or ratio.max() > 1.8
        or cosine.min() < 0.75
    ):
        raise ValueError("Local distortion")
    return dict(
        min_area=float(ratio.min()),
        max_area=float(ratio.max()),
        min_cos=float(cosine.min()),
    )
