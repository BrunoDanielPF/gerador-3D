"""Fit a bounded continuous displacement field to current-view contours on CUDA."""

import numpy as np
import cv2
from .region_shape import TRAIN


def constraints(points, camera, mask, target, active):
    size = len(mask)
    clip = np.column_stack((points, np.ones(len(points)))) @ camera.T
    xy = clip[:, :2] / clip[:, 3:] * [size / 2, -size / 2] + size / 2
    x, y = xy.round().astype(int).clip(0, size - 1).T

    def distance(m):
        return cv2.distanceTransform(m.astype("uint8"), cv2.DIST_L2, 5)

    edge = distance(mask) - distance(~mask)
    ref = distance(target) - distance(~target)
    use = active & (abs(edge[y, x]) <= 2.4)
    ids = np.flatnonzero(use)
    dy, dx = np.gradient(cv2.GaussianBlur(edge, (0, 0), 1.5))
    normal = np.column_stack((dx[y, x], dy[y, x]))[ids]
    normal /= np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 0.1)
    jac = (
        camera[:2, :3] - (clip[ids, :2] / clip[ids, 3:])[:, :, None] * camera[3, :3]
    ) / clip[ids, 3:, None]
    direction = ((normal * [size / 2, -size / 2])[:, None, :] @ jac)[:, 0]
    amount = (edge[y, x] - ref[y, x])[ids].clip(-18, 18)
    return ids, direction, amount


def learn(points, parts, cameras, frames, refs, masks):
    import torch
    from torch import nn

    torch.manual_seed(17)
    # One network for all touching pieces keeps duplicate UV corners coincident.
    xyz, rev = np.unique(points, axis=0, return_inverse=True)
    rev = rev.ravel()
    h = np.ptp(xyz[:, 1])
    active = np.zeros(len(xyz), bool)
    active[rev[parts]] = True
    if not active.any():
        return np.zeros_like(points)
    from scipy.spatial import cKDTree

    distance = cKDTree(xyz[active]).query(xyz)[0] / h
    weights = np.clip(1 - distance / 0.065, 0, 1)
    weights = weights**2 * (3 - 2 * weights)
    inputs = []
    for r in TRAIN:
        mask = frames[r][:, :, 3] > 0.5
        inputs.append(
            constraints(xyz, cameras[r][1], mask, refs[r][:, :, 3] > 127, active)
        )
        for old, new in masks[r]:
            if np.array_equal(old, new) or min(old.sum(), new.sum()) < 50:
                continue
            inputs.append(constraints(xyz, cameras[r][1], old, new, active))
    ids, dirs, amount = (np.concatenate(items) for items in zip(*inputs))
    if len(ids) < 12:
        return np.zeros_like(points)

    def tensor(arr):
        return torch.as_tensor(arr, device="cuda", dtype=torch.float32)

    coord = tensor((xyz - xyz[active].mean(0)) * 5 / h)
    index = torch.as_tensor(ids, device="cuda")
    d = tensor(dirs)
    target = tensor(amount)
    model = nn.Sequential(
        nn.Linear(3, 32),
        nn.Tanh(),
        nn.Linear(32, 32),
        nn.Tanh(),
        nn.Linear(32, 3),
        nn.Tanh(),
    ).cuda()
    optimizer = torch.optim.Adam(model.parameters(), lr=0.009)
    for _ in range(150):
        shift = model(coord[index])
        prediction = (shift * d).sum(1) * (0.038 * h)
        loss = (
            nn.functional.smooth_l1_loss(prediction, target, beta=2)
            + 0.08 * shift.square().mean()
        )
        optimizer.zero_grad()
        loss.backward()
        optimizer.step()
    with torch.no_grad():
        field = model(coord).cpu().numpy() * weights[:, None] * 0.038 * h
    return field[rev]


def dark_core(mask, ref):
    """Avoid a whole-face SAM expansion when a distinct dark central patch exists."""
    gray = cv2.cvtColor(ref[:, :, :3], cv2.COLOR_RGB2GRAY)
    values = gray[mask]
    if len(values) < 80 or np.percentile(values, 80) - np.percentile(values, 20) < 48:
        return mask
    threshold, _ = cv2.threshold(values, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    count, labels, stats, _ = cv2.connectedComponentsWithStats(
        (mask & (gray <= threshold)).astype("uint8")
    )
    if count < 2:
        return mask
    core = labels == (1 + stats[1:, 4].argmax())
    y, x = np.where(mask)
    if (
        not core[int(np.median(y)), int(np.median(x))]
        or not 0.32 < core.sum() / mask.sum() < 0.85
    ):
        return mask
    return core


def guarded(before, after):
    # Columns: silhouette mismatch, RGB error on common region.
    if (
        before.shape != (8, 2)
        or after.shape != before.shape
        or not np.isfinite([before, after]).all()
    ):
        return False
    delta = after - before
    return bool(
        (delta <= 0).all()
        and all(group[:, 0].sum() < 0 for group in (delta[:4], delta[4:]))
    )


def protect(pos, field, faces):
    from scipy.spatial import cKDTree
    from .region_shape import cross_products

    original = cross_products(pos, faces)
    result = field.copy()
    for _ in range(8):
        new = cross_products((pos + result).astype("f4").astype(float), faces)
        norm = np.linalg.norm(original, axis=1)
        ratio = np.linalg.norm(new, axis=1) / np.maximum(norm, 1e-24)
        dot = (original * new).sum(1) / np.maximum(norm**2, 1e-24)
        bad = (ratio < 0.7) | (ratio > 1.4) | (dot < 0.94 * ratio)
        if not bad.any():
            break
        distances = cKDTree(pos[faces[bad]].reshape(-1, 3)).query(pos)[0]
        weight = np.clip(distances / (np.ptp(pos[:, 1]) * 0.055), 0, 1)
        result *= (weight**2 * (3 - 2 * weight))[:, None]
    return result


def contacts(parts):
    """Find orphan body islands sharing multiple cut vertices with just one moving part."""
    import trimesh
    from scipy.spatial import cKDTree

    if "Body" not in parts:
        return []
    body = parts["Body"]
    xyz, idx = np.unique(body.vertices, axis=0, return_inverse=True)
    idx = idx.ravel()
    clusters = trimesh.graph.connected_components(idx[body.edges], min_len=1)
    trees = {name: cKDTree(m.vertices) for name, m in parts.items() if name != "Body"}
    fixes = []
    for group in clusters:
        if len(group) > len(xyz) * 0.01:
            continue
        matches = [
            n for n, t in trees.items() if (t.query(xyz[group])[0] < 1e-6).sum() >= 3
        ]
        if len(matches) == 1:
            fixes.append((matches[0], np.flatnonzero(np.isin(idx, group))))
    return fixes
