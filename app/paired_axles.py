"""Infer two axle pairs from side and oblique masks of an upright vehicle."""

import numpy as np
from scipy.optimize import least_squares
from scipy.optimize import linear_sum_assignment
from .component_depth import project
from .wheel_swap import wheel


def fit_pairs(masks, cams, bounds, palette):
    if not {"left", "right"} <= masks.keys():
        raise ValueError("Missing side evidence")
    centers = {}
    for r, regions in masks.items():
        if r in ("front", "back"):
            continue
        points = []
        for region in regions:
            y, x = np.nonzero(region)
            if not len(x):
                continue
            obs = np.array([x.mean(), y.mean(), np.ptp(y)])
            if any(np.linalg.norm(p[:2] - obs[:2]) < obs[2] * 0.45 for p in points):
                continue
            points.append(obs)
        if len(points) >= 2:
            centers[r] = np.array(points)
    if len(centers) != 6:
        raise ValueError("Insufficient axle coverage")
    size = len(masks["left"][0])
    mid = bounds.mean(0)
    h = np.ptp(bounds, axis=0)[1]

    def positions(q):
        width, front, back, radius = q * h
        return np.array(
            [
                [mid[0] + side * width, bounds[0, 1] + radius, mid[2] + z]
                for side in [1, -1]
                for z in (front, back)
            ]
        )

    def residual(q, detail=False):
        points = positions(q)
        out = []
        for r, observations in centers.items():
            cam, matrix = cams[r]
            pair = points[:2] if cam["position"][0] > mid[0] else points[2:]
            projected = project(pair, matrix, size)
            diameters = 2 * np.linalg.norm(
                project(pair + [0, q[3] * h, 0], matrix, size) - projected, axis=1
            )
            expected = np.column_stack([projected, diameters])
            distances = np.linalg.norm(
                expected[:, None, :] - observations[None, :, :], axis=2
            )
            _, match = linear_sum_assignment(distances)
            out.extend(expected - observations[match])
        return np.array(out).ravel()

    q = least_squares(
        residual,
        [0.26, 0.24, -0.24, 0.10],
        bounds=([0.15, 0.1, -0.4, 0.05], [0.4, 0.4, -0.1, 0.18]),
        loss="soft_l1",
        f_scale=5,
    ).x
    errors = residual(q).reshape(-1, 3)
    relative = np.linalg.norm(errors[:, :2], axis=1) / np.median(
        np.vstack(list(centers.values()))[:, 2]
    )
    if np.median(relative) > 0.4 or relative.max() > 0.75 or q[1] - q[2] <= 2 * q[3]:
        raise ValueError("Ambiguous wheel matches")
    radius = q[3] * h
    return [
        wheel(radius, radius * 0.65, palette, 0.09 * radius).apply_translation(c)
        for c in positions(q)
    ], relative


def hub_art(wheels, masks, refs):
    """Recover non-radial hub artwork from each side, leaving tire walls untouched."""
    for i, part in enumerate(wheels):
        r = "left" if i < 2 else "right"
        regions = sorted(masks[r], key=lambda m: np.nonzero(m)[1].mean())
        mask = regions[0 if i in (0, 3) else -1]
        y, x = np.nonzero(mask)
        q = 2 * (part.vertices - part.bounds.mean(0)) / part.extents
        u = q[:, 2] * (-1 if r == "left" else 1)
        v = -q[:, 1]
        a = np.int32(np.rint((u + 1) * np.ptp(x) * 0.5 + x.min())).clip(
            0, len(mask) - 1
        )
        b = np.int32(np.rint((v + 1) * np.ptp(y) * 0.5 + y.min())).clip(
            0, len(mask) - 1
        )
        keep = (np.hypot(u, v) < 0.72) & mask[b, a]
        part.visual.vertex_colors[keep, :3] = refs[r][b[keep], a[keep], :3]
