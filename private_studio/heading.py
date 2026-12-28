"""Require opposite side and oblique evidence before flipping a master."""

import numpy as np
from app.texturing import SurfaceRenderer
from .silhouette import align


def direction(reference, rendered):
    if reference.shape != rendered.shape or len(reference) != 8 or reference.ndim != 3:
        raise ValueError("Expected eight aligned masks")
    if not reference.any((1, 2)).all() or not rendered.any((1, 2)).all():
        raise ValueError("Empty view")

    def iou(candidate):
        return (reference & candidate).sum((1, 2)) / (reference | candidate).sum((1, 2))

    current = iou(rendered)
    opposite = iou(np.roll(rendered, 4, axis=0))
    diff = opposite - current
    suspect = bool(
        diff.mean() > 0.03
        and min(diff[2], diff[6]) > 0.035
        and (diff[[1, 3, 5, 7]] > 0.015).sum() >= 3
    )
    return dict(
        baseline=current.round(5).tolist(),
        opposite=opposite.round(5).tolist(),
        suspect=suspect,
        rotate=bool(suspect and diff.min() > -0.025),
    )


def inspect(mesh, folder):
    refs = []
    renders = []
    renderer = SurfaceRenderer(mesh, clay=True)
    try:
        for matrix, ref in align(mesh, folder, 320).values():
            refs.append(ref[:, :, 3] > 127)
            renders.append(renderer.render(matrix, 320)[:, :, 3] > 0.5)
    finally:
        renderer.close()
    return direction(np.stack(refs), np.stack(renders))
