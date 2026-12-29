"""Check a Y-up master for front/back reversal before any texture transfer."""

import cv2
import numpy as np
from app.coherent_control import ANGLES
from app.regional_projection import grid
from app.texturing import SurfaceRenderer
from .silhouette import align


def canonical(mask):
    center, span = grid(mask)
    scale = 180 / span
    return cv2.warpAffine(
        mask.astype("uint8"),
        np.column_stack((np.eye(2) * scale, 95.5 - center * scale)),
        (192, 192),
        flags=cv2.INTER_NEAREST,
    ).astype(bool)


def decide(source, rendered):
    if set(source) != set(ANGLES) or set(rendered) != set(ANGLES):
        raise ValueError("Expected eight views")
    by_angle = {angle: name for name, angle in ANGLES.items()}

    def overlap(a, b):
        if (
            a.dtype != bool
            or b.dtype != bool
            or a.shape != b.shape
            or not a.any()
            or not b.any()
        ):
            raise ValueError("Invalid silhouette")
        return float((a & b).sum() / (a | b).sum())

    scores = np.array(
        [
            [
                overlap(source[name], rendered[by_angle[(angle + yaw) % 360]])
                for name, angle in ANGLES.items()
            ]
            for yaw in (0, 180)
        ]
    )
    return decision(scores)


def decision(scores):
    scores = np.asarray(scores, dtype=float)
    if (
        scores.shape != (2, 8)
        or not np.isfinite(scores).all()
        or (scores < 0).any()
        or (scores > 1).any()
    ):
        raise ValueError("Expected two sets of eight overlap values")
    gain = scores[1] - scores[0]
    # Both opposing sides and both diagonal pairs must agree. Ambiguity keeps the original.
    rotate = bool(
        gain.mean() > 0.06
        and gain.min() > -0.05
        and (gain[[2, 6]] > 0.10).all()
        and (gain[[1, 3]] + gain[[5, 7]] > 0.04).all()
        and scores[1, [2, 6]].min() > 0.80
    )
    consensus = bool(
        gain.mean() > 0.03
        and (gain > 0.005).sum() >= 6
        and gain[[2, 6]].mean() > 0.01
        and gain.min() > -0.05
        and min(gain[::2].mean(), gain[1::2].mean()) > 0.01
    )
    return dict(
        suggested_degrees=180 if rotate or consensus else 0,
        paired=rotate,
        consensus=consensus,
        original=scores[0].round(5).tolist(),
        opposite=scores[1].round(5).tolist(),
    )


def inspect(mesh, folder):
    views = align(mesh, folder, 320)
    source = {}
    rendered = {}
    renderer = SurfaceRenderer(mesh)
    try:
        for name, (matrix, ref) in views.items():
            source[name] = canonical(ref[:, :, 3] > 127)
            rendered[name] = canonical(
                renderer.render(matrix, 320, positions=True)[:, :, 3] > 0.5
            )
    finally:
        renderer.close()
    return decide(source, rendered)
