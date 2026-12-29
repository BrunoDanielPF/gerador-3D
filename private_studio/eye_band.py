"""Local ownership of eye paint using paired frontal evidence and oblique witnesses."""

from itertools import combinations
import cv2
import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt
from app.texturing import SurfaceRenderer, rasterize_uv


def spots(image):
    valid = image[:, :, 3] > 240
    dark = valid & (image[:, :, :3].max(2) < 55)
    _, _, stats, centers = cv2.connectedComponentsWithStats(dark.astype("uint8"))
    return [
        (c, float(w), float(h))
        for c, (x, y, w, h, n) in zip(centers[1:], stats[1:], strict=True)
        if 3 <= w <= 34
        and 6 <= h <= 36
        and 0.32 * h <= w <= 1.25 * h
        and n >= 0.48 * w * h
        and x > 1
        and y > 1
    ]


def pairs(frame, plan):
    result = []
    width = plan["width"]
    for first, second in combinations(spots(frame), 2):
        (a, w, h), (b, u, v) = sorted([first, second], key=lambda item: item[0][0])
        gap = b[0] - a[0]
        center = (a + b) / 2
        if not (
            0.26 * width < gap < 0.86 * width
            and 0.16 * width < plan["row"] - center[1] < 1.05 * width
        ):
            continue
        if abs(center[0] - plan["center"]) > 0.10 * width or abs(
            a[1] - b[1]
        ) > 0.23 * max(h, v):
            continue
        if max(w / u, u / w, h / v, v / h) > 1.35 or gap < 2.6 * max(w, u):
            continue
        result.append((np.array([a, b]), (h + v) / 2))
    return sorted(result, key=lambda item: -item[0][:, 1].mean())


def project(xyz, matrix):
    return (xyz @ matrix[:2, :3].T + matrix[:2, 3]) * [256, -256] + 255.5


def witnesses(cameras, xyz, size):
    confirmed = []
    for role in ("front_left", "front_right"):
        image, _, matrix = cameras[role]
        evidence = spots(np.asarray(image))
        distances = []
        for point in project(xyz, matrix):
            distances.append(
                min(
                    (
                        np.linalg.norm(c - point) / size
                        for c, _, h in evidence
                        if 0.55 * size <= h <= 1.45 * size
                    ),
                    default=np.inf,
                )
            )
        confirmed.append(np.asarray(distances) <= 1.25)
    return bool(np.all(np.any(confirmed, axis=0)) and np.all(np.any(confirmed, axis=1)))


def detect(mesh, cameras, plan):
    if not plan:
        return None
    frame, _, matrix = cameras["front"]
    options = pairs(np.asarray(frame), plan)
    if not options:
        return None
    renderer = SurfaceRenderer(mesh)
    try:
        depth = renderer.render(matrix, 512, positions=True)
    finally:
        renderer.close()
    for centers, size in options:
        x, y = np.rint(centers).astype(int).T
        points = depth[y, x]
        if (points[:, 3] > 0.5).all() and witnesses(cameras, points[:, :3], size):
            return centers, size
    return None


def weight(xy, centers, size, band):
    if not size > 0:
        raise ValueError("Invalid mark height")
    distance = (xy[:, None, :] - centers[None, :, :]) / size
    # Extend outward toward the temples, never mirror texture from the other eye.
    if band:
        nearest = np.clip(xy[:, 0], centers[0, 0], centers[1, 0])
        distance[:, :, 0] = ((xy[:, 0] - nearest) / size)[:, None]
    radius = np.linalg.norm(distance / [1.45, 1.18], axis=2).min(1)
    return np.clip((1.15 - radius) / 0.45, 0, 1)


def localize(mesh, cameras, plan, face):
    pair = detect(mesh, cameras, plan)
    if pair is None:
        return {}, {}
    centers, size = pair
    base = np.asarray(mesh.visual.material.baseColorTexture.convert("RGB"))
    target = np.asarray(face.convert("RGB"))
    if base.shape != target.shape or base.shape[0] != base.shape[1]:
        raise ValueError("Incompatible textures")
    pos, _ = rasterize_uv(
        mesh, mesh.faces, mesh.visual.uv, np.arange(len(mesh.vertices)), len(base)
    )
    active = pos[:, :, 3] > 0.5
    xy = project(pos[active, :3], cameras["front"][2])
    _, nearest = distance_transform_edt(~active, return_indices=True)
    results = {}
    info = dict(centers=centers.tolist(), height=size)
    for name in ["eyes", "band"]:
        alpha = np.zeros(active.shape, np.float32)
        alpha[active] = weight(xy, centers, size, name == "band")
        alpha = alpha[tuple(nearest)][::-1]
        new = np.rint(base + alpha[:, :, None] * (target.astype("f") - base)).astype(
            "uint8"
        )
        info[name] = int(np.any(new != base, axis=2).sum())
        results[name] = Image.fromarray(new)
    return results, info
