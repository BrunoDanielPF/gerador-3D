"""Paint an isolated reference stroke once across the visible UV islands."""

import numpy as np
import cv2
from scipy.ndimage import distance_transform_edt
from PIL import Image
from app.texturing import rasterize_uv
from .mark_owner import sample
from .eye_band import project


def stencil(image, feature):
    gray = cv2.cvtColor(image, cv2.COLOR_RGBA2GRAY)
    _, label, stats, _ = cv2.connectedComponentsWithStats(
        ((gray < 74) & (image[:, :, 3] > 225)).astype("uint8")
    )
    matches = np.flatnonzero(np.all(stats[1:, :4] == feature["box"], axis=1)) + 1
    if len(matches) != 1:
        raise ValueError("Ambiguous eye stroke")
    core = (label == matches[0]).astype("uint8")
    border = cv2.dilate(core, np.ones((3, 3), "uint8"))
    alpha = np.maximum(core, border * np.clip((165.0 - gray) / 91, 0, 1))
    return np.repeat(alpha[:, :, None], 3, axis=2).astype("f")


def place(mesh, clean, refs, features, matrices, depths, transforms, anchors):
    """Map the same frontal ink onto two independent oblique tangent planes."""
    base = np.array(clean.convert("RGB"))[::-1]
    if base.shape[0] != base.shape[1] or len(features) != 2:
        raise ValueError("Expected square atlas and two strokes")
    pos, _ = rasterize_uv(
        mesh, mesh.faces, mesh.visual.uv, np.arange(len(mesh.vertices)), len(base)
    )
    valid = pos[:, :, 3] > 0.5
    points = pos[valid, :3]
    scale = transforms["front"][0]
    _, nearest = distance_transform_edt(~valid, return_indices=True)
    layers = []
    for f in features:
        layers.append(stencil(refs["front"], f))
    result = {}
    for key, pair in anchors.items():
        if np.shape(pair) != (2, 3) or not np.isfinite(pair).all():
            raise ValueError("Missing eye anchor")
        colors = base[valid].copy()
        modified = np.zeros(len(colors), bool)
        for i, (anchor, f) in enumerate(zip(pair, features, strict=True)):
            role = ("front_right", "front_left")[i]
            if key == "robust" and f["kind"] == "dot":
                role = "front"
            matrix = matrices[role]
            radius = max(f["box"][2:]) * scale
            candidates = np.flatnonzero(
                np.linalg.norm(points - anchor, axis=1)
                * 256
                * np.linalg.norm(matrix[0, :3])
                < radius * 1.5
            )
            xy = project(points[candidates], matrix)
            pixels = np.rint(xy).astype(int)
            inside = np.all((pixels >= 0) & (pixels < 512), axis=1)
            x, y = pixels[inside].T
            hits = depths[role][y, x]
            diff = abs((points[candidates[inside]] - hits[:, :3]) @ matrix[2, :3]) * 256
            indices = candidates[inside][(hits[:, 3] > 0.5) & (diff < 2)]
            if not len(indices):
                raise ValueError("Occluded eye")
            coords = (project(points[indices], matrix) - project(anchor, matrix)) / (
                scale * np.array([1.0 if role == "front" else 1.15, 1.0])
            ) + f["center"]
            weight = sample(layers[i], coords)
            new = sample(refs["front"], coords)
            if not np.any(weight > 0.5) or modified[indices[weight[:, 0] > 0]].any():
                raise ValueError("Missing or overlapping strokes")
            colors[indices] = (
                np.rint(colors[indices] * (1 - weight) + new * weight)
                .clip(0, 255)
                .astype("uint8")
            )
            modified[indices[weight[:, 0] > 0]] = True
        active = np.zeros(valid.shape, bool)
        active[valid] = modified
        padded = active[tuple(nearest)]
        rgb = base.copy()
        rgb[valid] = colors
        rgb[padded] = rgb[tuple(nearest[:, padded])]
        result[key] = Image.fromarray(rgb[::-1])
    return result
