"""Preserve drawn mouth, nostrils and bilateral cheek strokes in proposed textures."""

import cv2
import numpy as np
from PIL import Image
from app.texturing import rasterize_uv
from .drawn_eyes import detect, references, render
from .eye_exposure import muzzle
from .eye_rays import project, depths_for


def whiskers(refs, group):
    """Require two separate, roughly horizontal strokes behind both profile eyes."""
    for role, sign in (("left", 1), ("right", -1)):
        eye = group[role][0]
        x, y = eye["center"]
        scale = eye["box"][2]
        image = refs[role]
        ink = (image[:, :, 0] < 105) & (image[:, :, 3] > 180)
        _, _, boxes, centers = cv2.connectedComponentsWithStats(ink.astype("uint8"))
        lines = []
        for (_, _, w, h, n), (cx, cy) in zip(boxes[1:], centers[1:]):
            if (
                0.25 * scale < sign * (cx - x) < 1.6 * scale
                and 0.12 * scale < cy - y < 1.25 * scale
                and 0.4 * scale < w < 1.5 * scale
                and w > 1.6 * h
                and n >= 5
            ):
                lines.append(cy)
        if len(lines) != 2 or abs(lines[0] - lines[1]) < 0.18 * scale:
            return False
    return True


def regions(points, old, center, width, kind, lines):
    """Coordinates are relative to the projected muzzle in units of eye spacing."""
    x, y, z = ((points - center) / width).T
    central = (
        (abs(x) < 0.34)
        & (y > -0.25)
        & (y < (0.68 if kind == "pair" else 0.24))
        & (abs(z) < 0.44)
    )
    cheek = (
        (abs(x) > 0.43) & (abs(x) < 1.3) & (abs(y) < 0.39) & (z > -1.15) & (z < 0.32)
    )
    # The cheek envelope may contain pelage. Only protect high-contrast ink there.
    return central, cheek & lines & (old.max(1) < 135)


def locate(frame, eyes, kind):
    found = muzzle(frame, eyes)
    if found is not None:
        return found if found[1] == kind else None
    # Mip filtering raises the minimum luminance of the smallest marks.
    candidates = [muzzle(frame, eyes, threshold=t) for t in (86, 94, 102)]
    if any(c is None or c[1] != kind for c in candidates):
        return None
    centers = np.array([c[0] for c in candidates])
    if np.linalg.norm(np.ptp(centers, axis=0)) > 0.06 * np.linalg.norm(
        eyes[1] - eyes[0]
    ):
        return None
    return np.median(centers, axis=0), kind


def preserve(mesh, folder, new, *, fixed=None):
    refs = references(folder)
    group = detect(refs)
    if not group or any(f["kind"] != "arc" for f in group["front"]):
        return new, None
    from .silhouette import align

    if fixed is None:
        transforms = {}
        fixed = (align(mesh, folder, 512, transforms=transforms), transforms)
    cameras, t = fixed
    eyes = np.asarray([a["center"] for a in group["front"]])
    ref = muzzle(refs["front"], eyes)
    if ref is None:
        return new, None
    frames = render(mesh, folder, group, fixed=fixed)
    try:
        _, _, image, _ = next(frames)
    finally:
        frames.close()
    scale, offset = t["front"]
    found = locate(image, eyes * scale + offset, ref[1])
    if not found or found[1] != ref[1]:
        return new, None
    center, kind = found
    width = np.linalg.norm(eyes[1] - eyes[0]) * scale
    matrix = cameras["front"][0]
    pixel = np.rint(center).astype(int)
    hit = depths_for(mesh, {"front": matrix})["front"][pixel[1], pixel[0]]
    if hit[3] < 0.5:
        return new, None
    depth = -matrix[2, :3] * 256
    origin = np.r_[center, hit[:3] @ depth]
    base = np.asarray(mesh.visual.material.baseColorTexture.convert("RGB"))[::-1]
    if new.size != (len(base), len(base)) or base.shape[1] != len(base):
        raise ValueError("Expected matching square textures")
    colors = np.array(new.convert("RGB"))[::-1]
    pos, _ = rasterize_uv(
        mesh, mesh.faces, mesh.visual.uv, np.arange(len(mesh.vertices)), len(base)
    )
    lines = whiskers(refs, group)
    near = (pos[:, :, 3] > 0.5) & (
        abs(pos[:, :, 1] - hit[1]) < 1.6 * width / np.linalg.norm(depth)
    )
    indices = np.nonzero(near)
    xyz = pos[indices][:, :3]
    points = np.column_stack([project(xyz, matrix), xyz @ depth])
    masks = regions(points, base[indices], origin, width, kind, lines)
    stats = dict(kind=kind, whiskers=lines)
    kernel = np.ones((2 * max(1, round(len(base) / 512)) + 1,) * 2, np.uint8)
    for key, mask in zip(["muzzle", "cheeks"], masks):
        texture = np.zeros(base.shape[:2], np.uint8)
        texture[indices] = mask
        lock = cv2.dilate(texture, kernel) > 0
        stats[key] = int(np.any(colors[lock] != base[lock], axis=1).sum())
        colors[lock] = base[lock]
    return Image.fromarray(colors[::-1]), stats
