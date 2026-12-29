"""Constrained transfer inside corresponding foreground strips in the eight images."""

import numpy as np
import cv2
from app.texturing import SurfaceRenderer
from .silhouette import align


def run_bounds(mask):
    # Per-row inclusive bounds of each uninterrupted foreground interval.
    x = np.arange(mask.shape[1], dtype=np.int32)[None, :]
    left = np.maximum.accumulate(np.where(mask, -1, x), axis=1) + 1
    right = (
        np.minimum.accumulate(np.where(mask, mask.shape[1], x)[:, ::-1], axis=1)[
            :, ::-1
        ]
        - 1
    )
    return left, right


def match_strips(actual, reference):
    """Align a small surface strip along its narrower axis, keeping gaps intact."""
    if actual.shape != reference.shape or actual.ndim != 2:
        raise ValueError("Mismatched masks")
    y, x = np.indices(actual.shape, dtype=np.int32)
    tx, ty = x.copy(), y.copy()
    limit = min(actual.shape) * 0.22
    best = np.full(actual.shape, limit)
    for vertical in [False, True]:
        a, b = (actual.T, reference.T) if vertical else (actual, reference)
        left, right = run_bounds(a)
        u, v = run_bounds(b)
        width = right - left + 1
        center = ((left + right) // 2).clip(0, a.shape[1] - 1)
        rows = np.arange(len(a))[:, None]
        start, end = u[rows, center], v[rows, center]
        span = end - start + 1
        ok = (
            a
            & b[rows, center]
            & (width >= 4)
            & (span >= 4)
            & (span >= 0.55 * width)
            & (span <= 1.7 * width)
        )
        ok &= np.abs((start + end) - (left + right)) < 0.75 * width
        pos = (np.arange(a.shape[1])[None, :] - left + 0.5) / np.maximum(width, 1)
        mapped = np.floor(start + pos * span).astype(np.int32)
        if vertical:
            ok, width, mapped = ok.T, width.T, mapped.T
        use = ok & (width < best)
        best[use] = width[use]
        tx[use] = (x if vertical else mapped)[use]
        ty[use] = (mapped if vertical else y)[use]
    return tx, ty


def choose(colors, weights):
    """Prefer a coherent family of colors and keep one real sample per point."""
    if len(weights) != 8 or colors.shape != (*weights.shape, 3):
        raise ValueError("Eight cameras required")
    scores = np.zeros_like(weights)
    votes = np.zeros(weights.shape, np.uint8)
    for i, c in enumerate(colors):
        for j, d in enumerate(colors):
            same = (np.abs(c - d).max(1) < 35) & (weights[j] > 0.03)
            scores[i] += weights[j] * same
            votes[i] += same
    scores[weights <= 0.03] = 0
    i = (scores + 0.04 * weights).argmax(0)
    cols = np.arange(weights.shape[1])
    strong = (
        (scores[i, cols] > 0.62 * weights.sum(0))
        & (votes[i, cols] >= 2)
        & (scores[i, cols] > 0.24)
    )
    return colors[i, cols], strong


def recover(mesh, folder, xyz, normals):
    colors = []
    weights = []
    renderer = SurfaceRenderer(mesh, clay=True)
    size = 512
    try:
        for matrix, ref in align(mesh, folder, size).values():
            depth = renderer.render(matrix, size, positions=True)
            actual = depth[:, :, 3] > 0.5
            tx, ty = match_strips(actual, ref[:, :, 3] > 200)
            projected = xyz @ matrix[:2, :3].T + matrix[:2, 3]
            x, y = (
                np.floor((projected * [1, -1] + 1) * size / 2)
                .astype(int)
                .clip(0, size - 1)
                .T
            )
            u, v = tx[y, x], ty[y, x]
            facing = normals @ (-matrix[2, :3] / np.linalg.norm(matrix[2, :3]))
            delta = np.linalg.norm(depth[y, x, :3] - xyz, axis=1) / mesh.extents.max()
            # Exclude background, occlusions and printed edges near the sample.
            kernel = np.ones((3, 3), np.uint8)
            edge = (cv2.dilate(ref, kernel) - cv2.erode(ref, kernel)).max(2) > 45
            seen = (
                (facing > 0.18)
                & (delta < 0.01)
                & actual[y, x]
                & (ref[v, u, 3] > 245)
                & ~edge[v, u]
            )
            colors.append(ref[v, u, :3].astype(np.float32))
            weights.append((seen * facing**2).astype(np.float32))
    finally:
        renderer.close()
    return choose(np.stack(colors), np.stack(weights))


def hole_mask(ref, silhouette):
    """Ignore white patches only where a projected opening supports that inference."""
    white = (ref[:, :, :3].min(2) >= 247) & (ref[:, :, 3] > 200)
    if not np.any(white) or not np.any(silhouette):
        return np.zeros_like(white)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(white.astype("uint8"), 8)
    background = ~cv2.dilate(
        silhouette.astype("uint8"), np.ones((3, 3), "uint8")
    ).astype(bool)
    counts = np.bincount(labels[background], minlength=n)
    area = stats[:, cv2.CC_STAT_AREA]
    use = (area >= 64) & (counts >= 0.70 * area)
    use[0] = False
    return use[labels] & background


def openings(mesh, folder, refs):
    transforms = {}
    views = align(mesh, folder, 512, transforms=transforms)
    renderer = SurfaceRenderer(mesh, clay=True)
    result = {}
    removed = {}
    try:
        for role, (matrix, _) in views.items():
            shape = renderer.render(matrix, 512)[:, :, 3] > 0.5
            ref = refs[role].copy()
            scale, offset = transforms[role]
            mask = cv2.warpAffine(
                shape.astype("uint8"),
                np.column_stack((np.eye(2) * scale, offset)),
                (512, 512),
                flags=cv2.INTER_NEAREST | cv2.WARP_INVERSE_MAP,
            )
            holes = hole_mask(ref, mask > 0)
            ref[holes, 3] = 0
            result[role] = ref
            removed[role] = int(holes.sum())
    finally:
        renderer.close()
    return result, removed
