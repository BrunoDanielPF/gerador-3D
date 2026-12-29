"""Use a single diagonal reference for each eye and its immediate surround."""

import cv2
import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt
from app.texturing import rasterize_uv
from .orbit_fit import match, candidates
from .recess import paired


def locate(frames):
    result = paired(cv2.resize(frames[0], (512, 512)))
    if result is None:
        return
    pair, _, cut = result
    eyes = []
    for (center, wh, _), view in zip(pair, (7, 1), strict=True):
        c, w = center * 1.5, wh * 1.5
        expected = np.array([384 + 0.2 * (c[0] - 384), c[1]])
        target = match(candidates(frames[view], cut), expected, w)
        if target is None:
            return
        pos, size = target
        if size[0] < 0.7 * w[0] or abs(c[1] - pos[1]) > 0.28 * w[1]:
            return
        eyes.append((view, pos, size, c, w))
    if np.abs(eyes[0][1][0] + eyes[1][1][0] - 768) > 0.18 * sum(v[2][0] for v in eyes):
        return
    return eyes


def project(xyz, view):
    angle = np.pi * view / 4
    right = np.array([np.cos(angle), 0.0, -np.sin(angle)])
    direct = np.array([np.sin(angle), 0.14, np.cos(angle)])
    direct /= np.linalg.norm(direct)
    return xyz @ np.stack([right, -np.cross(direct, right)]).T + 383.5, direct


def registered(mesh, folder):
    """Recover the working camera frames from the submitted crops alone."""
    xyz = (mesh.vertices - mesh.bounds.mean(0)) * (
        768 * 2.5 / 2.7 / np.linalg.norm(mesh.extents)
    )
    frames = {}
    for view, role in ((0, "front"), (1, "front_left"), (7, "front_right")):
        with Image.open(folder / "references" / (role + ".png")) as im:
            image = np.asarray(im.convert("RGBA"))
        uv, _ = project(xyz, view)
        y, x = np.where(image[:, :, 3] > 127)
        if not len(x) or max(np.ptp(x), np.ptp(y)) < 10:
            raise ValueError("Empty reference")
        factor = np.ptp(uv, axis=0).max() / max(np.ptp(x), np.ptp(y))
        shift = (
            uv.min(0)
            + uv.max(0)
            - factor * np.array([x.min() + x.max(), y.min() + y.max()])
        ) / 2
        frames[view] = cv2.warpAffine(
            image, np.column_stack([np.eye(2) * factor, shift]), (768, 768)
        )
    return frames


def rear_weight(xyz):
    """Protect the nearest visible surfaces in the three rear camera views."""
    from scipy.spatial import cKDTree

    exposed = np.zeros(len(xyz), bool)
    for view in (3, 4, 5):
        uv, direction = project(xyz, view)
        x, y = np.floor((uv + 0.5) / 2).astype(int).clip(0, 383).T
        z = xyz @ direction
        front = np.full((384, 384), -np.inf)
        np.maximum.at(front, (y, x), z)
        exposed |= z >= front[y, x] - 3.0
    distance = cKDTree(xyz[exposed]).query(xyz, workers=2, distance_upper_bound=14.0)[0]
    return np.clip((distance - 4) / 10, 0, 1)


def repair(mesh, texture, frames, eyes, mode):
    size = texture.width
    pos, norm = rasterize_uv(
        mesh, mesh.faces, mesh.visual.uv, np.arange(len(mesh.vertices)), size
    )
    surface = pos[:, :, 3] > 0.5
    scale = 768 * 2.5 / 2.7 / np.linalg.norm(mesh.extents)
    xyz = (pos[surface, :3] - mesh.bounds.mean(0)) * scale
    normals = norm[surface, :3]
    tex = np.array(texture.convert("RGB"))[::-1]
    rgb = tex[surface]
    result = rgb.copy()
    rear = rear_weight(xyz) if mode == "bounded" else None
    if rear is not None:
        mode = "single"
    for view, center, wh, c, w in eyes:
        sign = np.sign(c[0] - 384)
        uv, ray = project(xyz, view)
        # Triangulate depth from the frontal and diagonal horizontal positions.
        z = abs(c[0] - 384) - sign * (center[0] - 384) * np.sqrt(2)
        y = 0.14 * z - (c[1] - 384) * np.sqrt(1 + 0.14**2)
        local = xyz - [c[0] - 384, y, z]
        radius = np.linalg.norm(local / [w[0], w[1], w[0]], axis=1)
        dist = np.linalg.norm((uv - center) / wh, axis=1)
        a = np.clip((1.18 - radius) / 0.32, 0, 1) * np.clip((1.02 - dist) / 0.28, 0, 1)
        if mode in ("wide", "blend", "mapped", "single"):
            a = np.clip((1.57 - radius) / 0.35, 0, 1) * np.clip(
                (1.32 - dist) / 0.29, 0, 1
            )
            a *= np.clip((normals @ ray + 0.34) / 0.42, 0, 1)
            # Limit spill into the mouth and the back of the head.
            a *= np.clip((local[:, 1] / w[1] + 0.93) / 0.23, 0, 1) * np.clip(
                xyz[:, 2] / (0.38 * w[0]), 0, 1
            )
        else:
            a *= np.clip((normals @ ray + 0.1) / 0.32, 0, 1)
        a *= np.clip(xyz[:, 0] * sign / (w[0] * 0.28), 0, 1)
        if mode == "front":
            uv, _ = project(xyz, 0)
            view = 0
        if mode in ("blend", "mapped", "single"):
            frontal, direction = project(xyz, 0)
            a *= np.clip((c[1] + 0.7 * w[1] - frontal[:, 1]) / (0.16 * w[1]), 0, 1)
        if mode == "mapped":
            # Move the coordinates within one diagonal, avoiding doubled catchlights.
            relative = (frontal - c) / w
            strength = np.clip(0.54 - relative[:, 0] * sign, 0, 1)
            strength *= np.clip((xyz[:, 2] - z) / w[0] + 0.65, 0, 1)
            delta = center + relative * wh - uv
            uv = uv + strength[:, None] * np.clip(delta, -0.36 * wh, 0.36 * wh)
        if mode == "single":
            # Keep a single source for the iris and catchlights. Near the nose
            # compensate for foreshortening without stretching the outer rim.
            relative = (frontal - c) / w
            weight = np.clip(0.35 - 0.85 * relative[:, 0] * sign, 0, 1)
            weight *= np.clip((xyz[:, 2] - z) / w[0] + 0.72, 0, 1)
            offset = np.clip(center + relative * wh - uv, -0.28 * wh, 0.28 * wh)
            uv = uv + 0.65 * weight[:, None] * offset
            a *= np.clip((center[1] + 0.68 * wh[1] - uv[:, 1]) / (0.14 * wh[1]), 0, 1)
        if rear is not None:
            a *= rear
        ids = np.flatnonzero(a > 0)
        sample = np.empty((len(ids), 4), np.uint8)
        for start in range(0, len(ids), 16000):
            sl = slice(start, start + 16000)
            sample[sl] = cv2.remap(
                frames[view],
                uv[ids[sl]].astype("f").reshape(-1, 1, 2),
                None,
                cv2.INTER_LINEAR,
            )[:, 0]
        if mode == "blend":
            x, y = np.rint(frontal[ids]).astype(int).clip(0, 767).T
            other = frames[0][y, x]
            strength = np.clip(0.45 + (normals[ids] @ (direction - ray)) * 1.9, 0, 1)
            strength *= other[:, 3] > 245
            sample[:, :3] = np.rint(
                sample[:, :3] * (1 - strength[:, None])
                + other[:, :3] * strength[:, None]
            ).astype("uint8")
        alpha = a[ids, None] * (sample[:, 3:4] > 245)
        result[ids] = np.rint((1 - alpha) * rgb[ids] + alpha * sample[:, :3]).astype(
            "uint8"
        )
    mask = np.zeros_like(surface)
    mask[surface] = (result != rgb).any(1)
    tex[surface] = result
    distance, indices = distance_transform_edt(~surface, return_indices=True)
    margin = (~surface) & (distance <= 8) & mask[tuple(indices)]
    tex[margin] = tex[indices[0, margin], indices[1, margin]]
    return Image.fromarray(tex[::-1]), int(mask.sum())
