"""Conservative color recovery for gaps left by face diffusion."""

import numpy as np
from scipy.spatial import cKDTree


def consensus(colors, query, prior):
    """Require a compact neighborhood and a mixture on its line to the prior."""
    mid = np.median(colors, axis=1)
    spread = np.max(abs(colors - mid[:, None, :]), axis=2)
    direction = prior - mid
    span = np.sum(direction**2, axis=1)
    ratio = np.sum((query - mid) * direction, axis=1) / np.maximum(span, 1)
    error = np.max(abs(query - mid - direction * ratio[:, None]), axis=1)
    return mid, ((spread <= 14).mean(1) >= 0.83) & (span > 45**2) & (ratio > 0.12) & (
        ratio < 1.05
    ) & (error < 9)


def repair(mesh, ids, points, normals, rgb, missing, observed, prior):
    parts = np.asarray(
        mesh.vertex_attributes.get("_PART_ID", np.zeros(len(mesh.vertices)))
    ).ravel()[mesh.faces]
    if np.any(parts != parts[:, :1]):
        raise ValueError("Mixed material")
    labels = parts[ids, 0]
    values = rgb.astype(float).copy()
    suspect = missing & (abs(values - prior).max(1) <= 60)
    updated = np.zeros(len(values), bool)
    size = mesh.extents.max()
    if not np.isfinite(size) or size <= 0:
        raise ValueError("Invalid size")
    for part in np.unique(labels[suspect]):
        subset = labels == part
        src = np.flatnonzero(subset & (observed | (missing & ~suspect)))
        dst = np.flatnonzero(subset & suspect)
        if len(src) < 12:
            continue
        tree = cKDTree(points[src])
        for i in range(0, len(dst), 16000):
            target = dst[i : i + 16000]
            dist, index = tree.query(points[target], k=12)
            neighbors = src[index]
            facing = (normals[neighbors] * normals[target, None, :]).sum(2)
            mid, valid = consensus(values[neighbors], values[target], prior)
            valid &= (dist[:, -1] < size * 0.045) & ((facing > 0.3).sum(1) >= 9)
            updated[target[valid]] = True
            values[target[valid]] = mid[valid]
    return values, updated


def palette_guard(original, studio, proposal, refs):
    """Only replace an unsupported hue with a color present in two views."""
    from .paint import ANGLES

    if (
        set(refs) != set(ANGLES)
        or original.shape != studio.shape
        or proposal.shape != studio.shape
    ):
        raise ValueError("Incomplete evidence")
    change = (studio != proposal).any(2)
    result = studio.copy()
    if not change.any():
        return result
    before = studio[change].astype(float)
    raw = original[change].astype(float)
    after = proposal[change].astype(float)
    votes = np.zeros(len(before), int)
    valid = np.ones(len(before), bool)
    for image in refs.values():
        pixels = image[image[:, :, 3] > 240, :3]
        if len(pixels) < 100:
            return result
        tree = cKDTree(np.unique(pixels, axis=0))
        valid &= (tree.query(before, p=np.inf)[0] > 20) & (
            tree.query(raw, p=np.inf)[0] > 20
        )
        votes += tree.query(after, p=np.inf)[0] <= 8
    use = valid & (votes >= 2)
    result[change] = np.where(use[:, None], after, before)
    return result
