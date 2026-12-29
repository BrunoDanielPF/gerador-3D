"""Cross-view material boundaries sampled in a common tangent frame."""

import numpy as np
from app.texturing import SurfaceRenderer
from .silhouette import align


def select(samples, weights):
    """Require two visible cameras to confirm the center and a directional step."""
    if samples.shape != (*weights.shape, 5, 3) or weights.shape[0] != 8:
        raise ValueError("Expected eight views of five RGB samples")
    samples = samples.astype("f")
    steps = samples[:, :, 1:] - samples[:, :, :1]
    best = np.zeros(weights.shape[1])
    rgb = np.zeros((len(best), 3), dtype="f")
    for i in range(7):
        for j in range(i + 1, 8):
            ids = np.flatnonzero((weights[i] > 0.25) & (weights[j] > 0.25))
            if not len(ids):
                continue
            a, b = steps[i, ids], steps[j, ids]
            close = np.abs(samples[i, ids, 0] - samples[j, ids, 0]).max(1) < 24
            step = (np.minimum(abs(a), abs(b)) > 45) & (a * b > 0)
            agree = (abs(a - b).max(2) < 32) & step.any(2)
            valid = close & agree.any(1) & (np.mean(abs(a - b), axis=(1, 2)) < 18)
            score = weights[i, ids] * weights[j, ids]
            use = valid & (score > best[ids])
            take = ids[use]
            best[take] = score[use]
            camera = np.where(weights[i, take] >= weights[j, take], i, j)
            rgb[take] = samples[camera, take, 0]
    return rgb, best > 0


def tangents(normals):
    unit = normals / np.maximum(1e-8, np.linalg.norm(normals, axis=1, keepdims=True))
    axis = np.eye(3, dtype="f")[np.abs(unit).argmin(1)]
    u = np.cross(unit, axis)
    u /= np.maximum(1e-8, np.linalg.norm(u, axis=1, keepdims=True))
    v = np.cross(unit, u)
    return unit, np.stack([np.zeros_like(u), u, -u, v, -v], axis=1)


def patterns(mesh, folder, xyz, normals):
    views = align(mesh, folder, 512)
    renderer = SurfaceRenderer(mesh, clay=True)
    try:
        cameras = [
            (m, ref, renderer.render(m, 512, positions=True))
            for m, ref in views.values()
        ]
    finally:
        renderer.close()
    extent = mesh.extents.max()
    colors = np.zeros_like(xyz)
    found = np.zeros(len(xyz), bool)
    for start in range(0, len(xyz), 32768):
        sl = slice(start, start + 32768)
        n, offset = tangents(normals[sl])
        points = xyz[sl, None, :] + offset * (0.014 * extent)
        samples = []
        weights = []
        for matrix, ref, depth in cameras:
            camera = -matrix[2, :3] / np.linalg.norm(matrix[2, :3])
            facing = n @ camera
            xy = (points @ matrix[:2, :3].T + matrix[:2, 3]) * [256, -256] + 255.5
            pixels = np.rint(xy).astype(int)
            inside = ((pixels >= 0) & (pixels < 512)).all((1, 2))
            x, y = pixels.clip(0, 511).transpose(2, 0, 1)
            hit = depth[y, x]
            rgba = ref[y, x]
            clear = (
                (rgba[:, :, 3] > 245)
                & (hit[:, :, 3] > 0.5)
                & (np.linalg.norm(hit[:, :, :3] - points, axis=2) < extent * 0.009)
            )
            samples.append(rgba[:, :, :3])
            weights.append(facing * clear.all(1) * inside)
        colors[sl], found[sl] = select(np.stack(samples), np.stack(weights))
    return colors, found
