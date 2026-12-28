"""Eight-view surface constraints. No training data outside the supplied views."""

import numpy as np
from .local_detail import constraints
from .texturing import SurfaceRenderer


def project(xyz, matrix, size):
    clip = xyz @ matrix[:, :3].T + matrix[:, 3]
    return (clip[:, :2] / clip[:, 3:] * [0.5, -0.5] + 0.5) * size


def depth_maps(mesh, cams, size):
    renderer = SurfaceRenderer(mesh, clay=True)
    try:
        return {
            r: renderer.render(m, size, positions=True) for r, (_, m) in cams.items()
        }
    finally:
        renderer.close()


def ray_limits(points, eye, cameras, targets, role, extent):
    """Bound each visible ray using the seven other foreground masks."""
    direction = points - np.asarray(eye)
    direction /= np.linalg.norm(direction, axis=1, keepdims=True)
    steps = np.linspace(-0.065, 0.065, 27) * extent
    samples = points[:, None, :] + direction[:, None, :] * steps[None, :, None]
    votes = np.zeros(samples.shape[:2], dtype=int)
    for name, (_, matrix) in cameras.items():
        if name == role:
            continue
        mask = targets[name]
        uv = project(samples.reshape(-1, 3), matrix, len(mask)).reshape(*votes.shape, 2)
        valid = ((uv >= 0) & (uv < len(mask))).all(2)
        col, row = uv.astype(int).clip(0, len(mask) - 1).transpose(2, 0, 1)
        votes += mask[row, col] & valid
    # If there is no observed crossing, there is no depth measurement.
    inside = votes == len(cameras) - 1
    first = inside.argmax(1)
    valid = inside.any(1) & (first > 0) & (first < len(steps) - 1)
    valid &= inside[np.arange(len(points)), np.minimum(first + 1, len(steps) - 1)]
    return direction, steps[first], valid


def component_field(vertices, cameras, surfaces, targets, extent):
    """Train one smooth 3D deformation per part, using only visible vertices."""
    import torch
    from torch import nn

    xyz, rev = np.unique(vertices, axis=0, return_inverse=True)
    constraints_all = []
    depths = {}
    for name, (cam, matrix) in cameras.items():
        image = surfaces[name]
        size = len(image)
        uv = project(xyz, matrix, size)
        x, y = uv.astype(int).clip(0, size - 1).T
        visible = (image[y, x, 3] > 0.5) & (
            np.linalg.norm(image[y, x, :3] - xyz, axis=1) < 0.014 * extent
        )
        ids = np.flatnonzero(visible)
        ray, shift, ok = ray_limits(
            xyz[ids], cam["position"], cameras, targets, name, extent
        )
        scale = size * 0.5 / extent
        depths[name] = int(ok.sum())
        constraints_all.append((ids[ok], ray[ok] * scale, shift[ok] * scale))
        constraints_all.append(
            constraints(xyz, matrix, image[:, :, 3] > 0.5, targets[name], visible)
        )
    indices, dirs, amount = (np.concatenate(x) for x in zip(*constraints_all))
    if len(indices) < 15 or sum(v > 0 for v in depths.values()) < 2:
        return np.zeros_like(vertices), depths
    torch.manual_seed(23)

    def gpu(x):
        return torch.as_tensor(x, dtype=torch.float32, device="cuda")

    coords = gpu((xyz - xyz.mean(0)) / max(np.ptp(xyz, axis=0).max(), 1e-6) * 2)
    idx = torch.as_tensor(indices, device="cuda")
    direction = gpu(dirs) * (0.055 * extent)
    target = gpu(amount)
    model = nn.Sequential(
        nn.Linear(3, 24),
        nn.Tanh(),
        nn.Linear(24, 24),
        nn.Tanh(),
        nn.Linear(24, 3),
        nn.Tanh(),
    ).cuda()
    opt = torch.optim.Adam(model.parameters(), lr=0.012)
    for _ in range(100):
        delta = model(coords[idx])
        loss = (
            nn.functional.smooth_l1_loss((delta * direction).sum(1), target, beta=1.5)
            + 0.12 * delta.square().mean()
        )
        opt.zero_grad()
        loss.backward()
        opt.step()
    with torch.no_grad():
        field = model(coords).cpu().numpy() * 0.055 * extent
    return field[rev.ravel()], depths


def join_fields(points, fields):
    """Pin interfaces with stationary parts and weld duplicated UV vertices."""
    _, rev = np.unique(points, axis=0, return_inverse=True)
    rev = rev.ravel()
    delta = np.vstack(fields)
    mean = np.zeros((rev.max() + 1, 3))
    np.add.at(mean, rev, delta)
    mean /= np.bincount(rev)[:, None]
    mean[rev[(delta == 0).all(1)]] = 0
    return mean[rev]
