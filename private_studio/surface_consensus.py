"""Recover small palette discontinuities with independent visible camera votes."""

import cv2
import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt
from app.texturing import rasterize_uv
from .eye_exposure import exposure
from .eye_rays import depths_for


def vote(base, samples, visible, dark, protected):
    # Choose a medoid supported by two other visible directions, never an average
    # of dissimilar materials. A conflicting near-black observation vetoes erasure.
    support = np.zeros_like(visible, dtype=np.uint8)
    for i in range(len(samples)):
        for j in range(i):
            agree = (
                visible[i] & visible[j] & (abs(samples[i] - samples[j]).max(1) <= 28)
            )
            support[i] += agree
            support[j] += agree
    idx = support.argmax(axis=0)
    chosen = samples[idx, np.arange(len(base))]
    delta = chosen - base
    agreed = (support.max(0) >= 2) & ~protected
    change = (
        agreed & (abs(delta).max(1) <= 52) & (base.max(1) > 100) & (chosen.max(1) > 100)
    )
    result = base.copy()
    result[change] += np.rint(0.52 * delta[change]).astype(np.int16)
    erase = (
        agreed
        & ~np.any(dark, axis=0)
        & (base.max(1) < 100)
        & (chosen.max(1) > 160)
        & (delta.mean(1) > 65)
    )
    repaired = result.copy()
    repaired[erase] = chosen[erase]
    return result, repaired


def repaint(mesh, cameras, protected, region=None):
    if len(cameras) != 8:
        raise ValueError("Expected eight cameras")
    base = np.array(mesh.visual.material.baseColorTexture.convert("RGB"))[::-1]
    if base.shape[:2] != protected.shape or base.shape[0] != base.shape[1]:
        raise ValueError("Incompatible atlas")
    pos, _ = rasterize_uv(
        mesh, mesh.faces, mesh.visual.uv, np.arange(len(mesh.vertices)), len(base)
    )
    valid = pos[:, :, 3] > 0.5
    mask = valid.copy()
    if region:
        center = np.asarray(region["center"])
        w = region["width"]
        for axis, (lo, hi) in enumerate([(-1.1, 1.1), (-0.6, 0.65), (-1.25, 0.95)]):
            mask &= (pos[:, :, axis] > center[axis] + lo * w) & (
                pos[:, :, axis] < center[axis] + hi * w
            )
    yy, xx = np.nonzero(mask)
    depths = depths_for(mesh, {r: c[0] for r, c in cameras.items()})
    data = []
    for role, (matrix, ref) in cameras.items():
        opaque = (ref[:, :, 3] > 245).astype(np.uint8)
        gray = cv2.cvtColor(ref, cv2.COLOR_RGBA2GRAY)
        smooth = cv2.GaussianBlur(ref[:, :, :3], (7, 7), 1.5)
        kernel = np.ones((7, 7), np.uint8)
        flat = (
            cv2.dilate(ref[:, :, :3], kernel) - cv2.erode(ref[:, :, :3], kernel)
        ).max(2) < 46
        valid_color = flat & (cv2.erode(opaque, kernel) > 0)
        ink = cv2.erode(gray, np.ones((13, 13), np.uint8)) < 100
        data.append((matrix, depths[role], smooth, valid_color, ink))
    outputs = [base.copy(), base.copy()]
    for start in range(0, len(yy), 65536):
        ids = (yy[start : start + 65536], xx[start : start + 65536])
        pts = pos[ids][:, :3]
        samples = []
        visible = []
        dark = []
        for matrix, depth, smooth, flat, ink in data:
            xy, ok = exposure(pts, matrix, depth)
            x, y = np.clip(xy.round().astype(int), 0, 511).T
            samples.append(smooth[y, x])
            visible.append(ok & flat[y, x])
            dark.append(ok & ink[y, x])
        result = vote(
            base[ids].astype(np.int16),
            np.array(samples, dtype=np.int16),
            np.array(visible),
            np.array(dark),
            protected[ids],
        )
        for out, colors in zip(outputs, result):
            out[ids] = colors
    nearest = distance_transform_edt(
        ~valid, return_distances=False, return_indices=True
    )
    for out in outputs:
        modified = np.any(out != base, axis=2)
        pad = (~valid) & modified[tuple(nearest)] & ~protected
        out[pad] = out[tuple(nearest[:, pad])]
    return [Image.fromarray(a[::-1]) for a in outputs]


def forehead(mesh, matrix, ref, anchors, eyes, protected, texture=None):
    """Transfer only a flat forehead patch relative to the registered eye pair."""
    from .eye_band import project
    from .mark_owner import sample

    if texture is None:
        texture = mesh.visual.material.baseColorTexture
    base = np.array(texture.convert("RGB"))[::-1]
    centers = project(np.asarray(anchors), matrix)
    span = centers[1, 0] - centers[0, 0]
    scale = eyes[1, 0] - eyes[0, 0]
    if span < 20 or scale < 20 or abs(np.diff(centers[:, 1])[0]) > 0.14 * span:
        return None
    pos, _ = rasterize_uv(
        mesh, mesh.faces, mesh.visual.uv, np.arange(len(mesh.vertices)), len(base)
    )
    valid = pos[:, :, 3] > 0.5
    roi = valid & ~protected
    mid = np.mean(anchors, axis=0)
    radius = np.linalg.norm(np.diff(anchors, axis=0))
    roi &= np.abs(pos[:, :, 0] - mid[0]) < radius * 0.6
    roi &= np.abs(pos[:, :, 1] - mid[1]) < radius * 0.7
    roi &= np.abs(pos[:, :, 2] - mid[2]) < radius * 0.65
    ids = np.nonzero(roi)
    if not len(ids[0]):
        return None
    depth = depths_for(mesh, {"front": matrix})["front"]
    xy, visible = exposure(pos[ids][:, :3], matrix, depth)
    local = (xy - centers.mean(0)) / span
    uv = eyes.mean(0) + local * scale
    # A uniform reference patch must cover the central band above the eyes.
    y, x = np.mgrid[-0.32:-0.05:18j, -0.24:0.24:25j]
    probe = eyes.mean(0) + np.column_stack((x.ravel(), y.ravel())) * scale
    if (probe < 1).any() or (probe >= 511).any():
        return None
    values = sample(ref, probe).astype(float)
    if (
        np.ptp(values, axis=0).max() > 48
        or np.min(ref[tuple(probe.round().astype(int).T[::-1])][:, 3]) < 245
    ):
        return None
    paint = sample(ref, uv).astype(float)
    inside = np.all((uv >= 1) & (uv < 511), axis=1)
    pixels = np.clip(uv.round().astype(int), 0, 511)
    visible &= inside & (ref[pixels[:, 1], pixels[:, 0], 3] >= 245)
    x, y = local.T
    weight = np.clip(
        np.minimum.reduce(
            [(0.43 - abs(x)) / 0.15, (-0.025 - y) / 0.085, (y + 0.44) / 0.12]
        ),
        0,
        1,
    )
    weight *= visible & (abs(paint - np.median(values, axis=0)).max(1) < 40)
    old = base[ids].astype(float)
    current = base.copy()
    current[ids] = np.rint(old + (paint - old) * weight[:, None]).astype(np.uint8)
    nearest = distance_transform_edt(
        ~valid, return_distances=False, return_indices=True
    )
    pad = (~valid) & np.any(current != base, axis=2)[tuple(nearest)] & ~protected
    current[pad] = current[tuple(nearest[:, pad])]
    return Image.fromarray(current[::-1])


def forehead_preview(
    mesh, folder, group, fixed, choice, refs, clean, tex, revised, stage
):
    from .drawn_eyes import render
    from .paint_package import update

    cameras, _ = fixed
    before = np.asarray(tex.convert("RGB"))
    changed = np.any(np.array(clean.convert("RGB")) != before, axis=2)
    guard = cv2.dilate(changed.astype("uint8"), np.ones((9, 9), "uint8")) > 0
    eyes = np.array([f["center"] for f in group["front"]])
    proposed = forehead(
        mesh,
        cameras["front"][0],
        refs["front"],
        choice["anchors"],
        eyes,
        guard[::-1],
        tex,
    )
    if proposed is None or np.any(np.asarray(proposed)[guard] != before[guard]):
        return None
    frames = [r[2] for r in render(mesh, folder, group, fixed=fixed, texture=proposed)]
    # Require a visible dark discontinuity in the original frontal render.
    old = cv2.cvtColor(revised[0], cv2.COLOR_RGBA2GRAY)
    new = cv2.cvtColor(frames[0], cv2.COLOR_RGBA2GRAY)
    if np.count_nonzero((old < 85) & (new > 135)) < 4:
        return None
    update(
        folder,
        stage,
        "model.glb",
        np.asarray(mesh.visual.material.baseColorTexture.convert("RGB")),
        proposed,
    )
    (stage / "model.glb").replace(folder / "forehead-alternative.glb")
    return frames
