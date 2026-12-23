"""Recover interrupted bands and brim contours from supported hat surfaces."""

import numpy as np
from PIL import Image
from scipy.optimize import least_squares
from scipy.spatial import cKDTree
from .region_shape import cross_products, normal_agreement


def chroma(rgb):
    return rgb / np.maximum(rgb.mean(axis=1, keepdims=True), 1) - 1


def palette(plan):
    if not plan or "hat" not in plan["bands"]:
        return
    votes = []
    for rgba, alpha, top, height in plan["refs"].values():
        rows = slice(top, top + int(height * plan["bands"]["hat"][1] * 0.8))
        rgb = rgba[rows, :, :3][alpha[rows]].astype(float)
        rgb = rgb[rgb.mean(1) > 48]
        if len(rgb) < 200:
            continue
        colors = chroma(rgb)
        base = np.median(colors, 0)
        other = colors @ base < -0.06
        if 0.01 < other.mean() < 0.32:
            votes.append([base, np.median(colors[other], 0)])
    if len(votes) < 6:
        return
    votes = np.array(votes)
    pair = np.median(votes, 0)
    if (np.linalg.norm(votes - pair, axis=2).max(1) < 0.16).sum() >= 6:
        return pair


def polar(par, pts):
    delta = pts - par[:3]
    axis = np.array([par[3], 1.0, par[4]])
    axis /= np.linalg.norm(axis)
    h = delta @ axis
    radial = delta - h[:, None] * axis
    x = np.array([1.0, -par[3], 0.0])
    x /= np.linalg.norm(x)
    angle = np.arctan2(radial @ x, radial @ np.cross(x, axis))
    return h, np.linalg.norm(radial, axis=1), angle, radial


def fit_ring(points):
    if len(points) < 120:
        return
    points = points[:: max(1, len(points) // 1800)]
    center = np.median(points, 0)
    radius = np.median(np.linalg.norm(points - center, axis=1))
    if not 0.05 < radius < 0.24:
        return

    def residual(par):
        h, r, _, _ = polar(par, points)
        return np.r_[h, r - par[5]]

    params = least_squares(
        residual,
        np.r_[center, 0.0, 0.0, radius],
        loss="soft_l1",
        f_scale=0.0075,
        max_nfev=60,
    ).x
    h, r, angle, _ = polar(params, points)
    good = (abs(h) < 0.22 * params[5]) & (abs(r - params[5]) < 0.15 * params[5])
    if (
        0.06 < params[5] < 0.2
        and np.linalg.norm(params[3:5]) < 1
        and good.mean() > 0.53
        and (np.histogram(angle[good], bins=16, range=(-np.pi, np.pi))[0] > 2).sum()
        >= 13
    ):
        return params


def restore_rim(mesh, par):
    # Estimate each short depression from the adjacent arcs. Never pull a
    # disconnected object toward the hat or change the underside of the head.
    vertices = np.asarray(mesh.vertices)
    h, r, angle, radial = polar(par, vertices / mesh.extents[1])
    radius = par[5]
    h, r = h / radius, r / radius
    region = (h > -0.48) & (h < -0.04) & (r > 1.14) & (r < 1.85)
    bins = np.floor((angle + np.pi) * 24 / (2 * np.pi)).astype(int) % 24
    profile = np.zeros(24)
    np.maximum.at(profile, bins[region], r[region])
    if profile.min() < 1.2:
        return dict(applied=False, reason="incomplete rim")
    expected = (np.roll(profile, 1) + np.roll(profile, -1)) / 2
    gap = expected - profile
    selected = (
        (gap > 0.065)
        & (gap < 0.22)
        & (abs(np.roll(profile, 1) - np.roll(profile, -1)) < 0.14)
    )
    if not selected.any():
        return dict(applied=False, reason="continuous rim")
    displacement = np.zeros(len(r))
    for i in np.flatnonzero(selected):
        distance = np.abs((angle * 12 / np.pi + 12 - i - 0.5 + 12) % 24 - 12)
        displacement = np.maximum(
            displacement, np.clip(1 - distance / 1.15, 0, 1) * min(0.06, gap[i] * 0.65)
        )
    displacement *= region * selected[bins] * np.clip((r - 1.14) / 0.21, 0, 1)
    trial = (
        vertices
        + radial * (mesh.extents[1] * displacement / np.maximum(r, 1e-6))[:, None]
    )
    if normal_agreement(cross_products(vertices, mesh.faces), trial, mesh.faces) < 0.85:
        return dict(applied=False, reason="normal change")
    after = np.zeros(24)
    np.maximum.at(after, bins[region], (r + displacement)[region])
    if np.any(abs(after - expected) > abs(profile - expected) + 1e-6) or not np.any(
        after > profile
    ):
        return dict(applied=False, reason="contour conflict")
    mesh.vertices = trial
    return dict(
        applied=True,
        sectors=int(selected.sum()),
        max_shift=float(displacement.max() * radius),
    )


def recover(mesh, plan):
    pair = palette(plan)
    if pair is None:
        return dict(applied=False)
    from .texturing import rasterize_uv

    mat = mesh.visual.material
    image = np.array(mat.baseColorTexture)[::-1].copy()
    size = len(image)
    if size != image.shape[1]:
        return dict(applied=False)
    pos, norm = rasterize_uv(
        mesh, mesh.faces, mesh.visual.uv, np.arange(len(mesh.vertices)), size
    )
    height = mesh.extents[1]
    keep = (pos[:, :, 3] > 0) & (
        pos[:, :, 1] > mesh.bounds[1, 1] - height * (plan["bands"]["hat"][1] + 0.045)
    )
    pts = pos[keep][:, :3].astype(float) / height
    rgb = image[keep].astype(float)
    hue = chroma(rgb)
    main, accent = pair
    score = (hue - main) @ (accent - main) / np.sum((accent - main) ** 2)
    band = (
        (score > 0.77)
        & (rgb.mean(1) > 40)
        & (np.linalg.norm(hue - accent, axis=1) < 0.26)
    )
    par = fit_ring(pts[band])
    if par is None:
        return dict(applied=False)
    h, r, angle, _ = polar(par, pts)
    h, r = h / par[5], r / par[5]
    crown = (r > 0.73) & (r < 1.12) & (abs(h) < 0.36)
    valid = crown & band
    if valid.sum() < 80:
        return dict(applied=False)
    # Estimate the ribbon centre along the tilted crown, including its hidden side.
    basis = np.column_stack(
        [
            np.ones(len(h)),
            np.cos(angle),
            np.sin(angle),
            np.cos(2 * angle),
            np.sin(2 * angle),
        ]
    )
    center = basis @ np.linalg.lstsq(basis[valid], h[valid], rcond=None)[0]
    offset = abs(h - center)
    half = np.percentile(offset[valid], 85)
    if not 0.045 < half < 0.17:
        return dict(applied=False)
    brim = (r > 1.12) & (r < 1.78) & (h > -0.49) & (h < 0.08)
    # Large constant-colour fills can hide the ribbon and the crown.
    swatches, counts = np.unique(rgb[brim | crown], axis=0, return_counts=True)
    flat = np.all(rgb == swatches[counts.argmax()], axis=1) & (
        counts.max() > 0.025 * (brim | crown).sum()
    )
    straw = brim & ~flat & (score < 0.18) & (rgb.mean(1) > 115)
    spill = brim & ((score > 0.25) | flat)
    missing = crown & (offset < half * 1.05) & (score < 0.83)
    top = crown & (h > center + half * 1.05)
    repair = top & flat
    cloth = top & ~flat & (score < 0.18) & (rgb.mean(1) > 120)
    donors = valid & (offset < half)
    if (
        min(straw.sum(), donors.sum(), cloth.sum()) < 80
        or missing.sum() > valid.sum() * 1.05
        or spill.sum() > straw.sum() * 0.6
    ):
        return dict(applied=False)
    changed = {}
    updated = np.zeros(len(h), bool)
    for name, target, source in [
        ("brim", spill, straw),
        ("ribbon", missing, donors),
        ("crown", repair, cloth),
    ]:
        features = np.column_stack([pts / par[5], norm[keep][:, :3] * 0.12])
        distances, ids = cKDTree(features[source]).query(features[target], k=8)
        use = distances[:, -1] < 0.85
        idx = np.flatnonzero(target)[use]
        rgb[idx] = np.median(rgb[source][ids[use]], axis=1)
        updated[idx] = True
        changed[name] = len(idx)
    image[keep] = np.rint(rgb).astype(np.uint8)
    touched = np.zeros(keep.shape, bool)
    touched[keep] = updated
    i, j = np.nonzero(touched)
    for dy in (3, -3, 2, -2, 1, -1, 0):
        for dx in (3, -3, 2, -2, 1, -1, 0):
            y, x = np.clip(i + dy, 0, size - 1), np.clip(j + dx, 0, size - 1)
            outside = pos[y, x, 3] == 0
            image[y[outside], x[outside]] = image[i[outside], j[outside]]
    mat.baseColorTexture = Image.fromarray(image[::-1])
    rim = restore_rim(mesh, par)
    return dict(
        applied=bool(sum(changed.values()) or rim["applied"]),
        rim=rim,
        changed=changed,
        spill=int(spill.sum()),
        missing=int(missing.sum()),
        support=int(valid.sum()),
    )


def complete_hat(mesh, plan):
    from .head_zones import stitch

    if not plan or "hat" not in plan["bands"]:
        return dict(applied=False)
    trial = mesh.copy()
    result = recover(trial, plan)
    if not result["applied"]:
        return result
    before = stitch(mesh, plan, (0.25, 0.75), only="hat")
    if "mean" not in before:
        return dict(applied=False)
    for _ in range(3):
        stitch(trial, plan, only="hat")
    after = stitch(trial, plan, (0.25, 0.75), only="hat")
    if "mean" not in after or any(after[k] > before[k] for k in ("mean", "p95")):
        return dict(applied=False, reason="seams")
    if result["rim"]["applied"]:
        mesh.vertices = trial.vertices.copy()
    mesh.visual.material.baseColorTexture = trial.visual.material.baseColorTexture
    return result
