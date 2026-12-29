"""Fit local reference edges to internal occlusions in an orthographic camera."""

import cv2
import numpy as np
from PIL import Image
from app.texturing import SurfaceRenderer


def shifts(depth, frame, reach=13):
    if depth.shape != frame.shape or frame.ndim != 3 or frame.shape[2] != 4:
        raise ValueError("Expected aligned depth and color")
    visible = (depth[:, :, 3] > 0.5) & (frame[:, :, 3] > 240)
    inside = cv2.erode(visible.astype("uint8"), np.ones((5, 5), "uint8")) > 0
    offsets = []
    for axis in [1, 0]:
        xyz = depth[:, :, :3]
        jumps = np.linalg.norm(xyz - np.roll(xyz, -1, axis), axis=2)
        edge = inside & (jumps > 0.045)
        diff = np.abs(
            frame[:, :, :3].astype("f") - np.roll(frame[:, :, :3], -1, axis).astype("f")
        ).max(2)
        diff[~inside] = 0
        # Require a stable neighboring transition in the same direction.
        diff = cv2.blur(diff, (1, 3) if axis == 1 else (3, 1))
        y, x = np.nonzero(edge)
        delta = np.arange(-reach, reach + 1)
        yy = np.clip(y[:, None] + delta * (axis == 0), 0, len(frame) - 1)
        xx = np.clip(x[:, None] + delta * (axis == 1), 0, frame.shape[1] - 1)
        strength = diff[yy, xx]
        score = np.minimum(strength, 75) - np.abs(delta) * 2
        top = score.argmax(1)
        use = score[np.arange(len(top)), top] > 24
        weight = np.zeros(edge.shape, "f")
        shift = np.zeros_like(weight)
        weight[y[use], x[use]] = 1
        shift[y[use], x[use]] = delta[top[use]]

        def blur(a):
            return cv2.GaussianBlur(a, (0, 0), 5)

        field = blur(shift) / np.maximum(blur(weight), 0.035)
        # Keep changes local and avoid folding the grid near competing edges.
        offsets.append(cv2.GaussianBlur(field, (0, 0), 2) * 0.75)
    return np.stack(offsets, 2) * inside[:, :, None]


def register(mesh, cameras):
    size = mesh.extents.max()
    if size <= 0:
        raise ValueError("Missing scale")
    result = {}
    report = {}
    rr = SurfaceRenderer(mesh)
    try:
        for name, (image, camera, matrix) in cameras.items():
            ref = np.asarray(image)
            depth = rr.render(matrix, 512, positions=True).copy()
            depth[:, :, :3] /= size
            field = shifts(depth, ref)
            grid = np.indices(field.shape[:2], dtype="f")[::-1].transpose(1, 2, 0)
            mapped = cv2.remap(ref, (grid + field).astype("f"), None, cv2.INTER_LINEAR)
            keep = (ref[:, :, 3] > 240) & (mapped[:, :, 3] > 240)
            mapped[~keep] = ref[~keep]
            mapped[:, :, 3] = ref[:, :, 3]
            report[name] = int((keep & (np.linalg.norm(field, axis=2) > 0.5)).sum())
            result[name] = (Image.fromarray(mapped), camera, matrix)
    finally:
        rr.close()
    return result, report
