"""Compare rescaled surfaces against the eight input crops, independently of benchmark renders."""

import numpy as np
import cv2
from .diagonal_fill import parallel_cameras
from .parallel_guard import check_marks
from app.texturing import SurfaceRenderer
from app.regional_projection import strength


def sample(mesh, folder, cameras=None):
    cameras = cameras or parallel_cameras(mesh, folder)
    renderer = SurfaceRenderer(mesh, uv_pass=True)
    tex = mesh.visual.material.baseColorTexture.convert("RGB")
    pixels = np.asarray(tex)[::-1].astype("f")
    stats = {}
    try:
        for role, (image, _, matrix) in cameras.items():
            ref = np.asarray(image)
            coords = renderer.render(matrix, 512, positions=True)
            model = coords[:, :, 3] > 0.5
            source = ref[:, :, 3] > 180
            valid = (
                cv2.erode((model & source).astype("uint8"), np.ones((7, 7), "uint8"))
                > 0
            )
            if valid.sum() < 500:
                raise ValueError("Insufficient coverage")
            uv = coords[:, :, :2] * tex.width - 0.5
            rgb = cv2.remap(pixels, uv, None, cv2.INTER_LINEAR)
            target = ref[:, :, :3].astype("f")
            marks = check_marks(ref, coords, [tex, tex])
            stats[role] = [
                float((model & source).sum() / (model | source).sum()),
                float(abs(rgb - target)[valid].mean()),
                float(abs(strength(rgb) - strength(target))[valid].mean()),
                [m["overlap"] for m in marks],
            ]
    finally:
        renderer.close()
    return stats


def verdict(before, after):
    from app.reference_sheet import REFERENCE_ROLES

    if set(before) != set(REFERENCE_ROLES) or set(before) != set(after):
        return "coverage"
    if any(
        not isinstance(row, (list, tuple))
        or len(row) < 3
        or any(type(n) not in (float, int) for n in row[:3])
        for table in (before, after)
        for row in table.values()
    ):
        return "coverage"
    prior, new = [
        np.array([table[r][:3] for r in REFERENCE_ROLES], float)
        for table in (before, after)
    ]
    if not np.isfinite([prior, new]).all():
        return "coverage"
    delta = new - prior
    if (delta[:, 0] < 0).any() or delta[:, 0].mean() < 0.005:
        return "shape"
    if (delta[:, 1:] > 0).any() or delta[:, 1].mean() > -1:
        return "paint"
    return None
