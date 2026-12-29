"""Symmetric head deformation estimated from paired eye tracks in five views."""

import numpy as np
from .eye_rays import tracks, project


def estimate(anchors, group, transforms, matrices):
    points = np.asarray(anchors, float)
    if points.shape != (2, 3) or not np.isfinite(points).all():
        raise ValueError("Invalid eye centers")
    width = points[1, 0] - points[0, 0]
    if width <= 0 or np.ptp(points[:, 1]) > width * 0.2:
        raise ValueError("Inconsistent pair")
    paths = tracks(group, transforms)
    equations = []
    errors = []
    for i, path in enumerate(paths):
        profile = ("right", "left")[i]
        if not {"front", profile, "front_" + profile} <= set(path):
            return None
        for role, (xy, _) in path.items():
            matrix = matrices[role]
            # Opposite X motions preserve the facial midline.
            equations.extend(
                matrix[:2, :3] * np.array([[256], [-256]]) * np.array([2 * i - 1, 1, 1])
            )
            errors.extend(xy - project(points[i], matrix))
    shift, _, rank, _ = np.linalg.lstsq(equations, errors, rcond=None)
    if rank != 3 or not np.isfinite(shift).all() or np.linalg.norm(shift) > width * 0.8:
        return None
    return dict(
        center=points.mean(0).tolist(), width=float(width), shift=shift.tolist()
    )


def deform(vertices, plan, gain, depth_only=False):
    center = np.array(plan["center"])
    width = plan["width"]
    xyz = (vertices - center) / width
    x, y, z = xyz.T

    # Smooth falloff under the jaw and behind the head. Leave the chassis fixed.
    def ramp(t):
        t = np.clip(t, 0, 1)
        return t * t * (3 - 2 * t)

    w = (
        ramp((y + 1.05) / 1.05)
        * ramp((z + 1.7) / 1.7)
        * ramp((1.65 - abs(x)) / 0.95)
        * ramp((1.3 - y) / 0.85)
    )
    dx, dy, dz = plan["shift"]
    if depth_only:
        dx = dy = 0
    delta = np.column_stack((dx * 2 * x, np.full_like(y, dy), np.full_like(z, dz)))
    return vertices + gain * w[:, None] * delta


def transport_frame(vertices, normals, tangents, moved, field):
    """Push tangents through the deformation and normals through its inverse transpose."""
    xyz = vertices[moved].astype(float)
    step = np.ptp(vertices, axis=0).max() * 1e-5
    jac = np.stack(
        [(field(xyz + d) - field(xyz - d)) / (2 * step) for d in np.eye(3) * step],
        axis=2,
    )
    if not np.isfinite(jac).all() or np.any(np.linalg.det(jac) <= 0):
        raise ValueError("Folded local frame")

    def unit(a):
        norm = np.linalg.norm(a, axis=1, keepdims=True)
        if not np.isfinite(norm).all() or (norm < 1e-8).any():
            raise ValueError("Degenerate direction")
        return a / norm

    n = unit(np.linalg.solve(jac.transpose(0, 2, 1), normals[moved, :, None])[:, :, 0])
    normals[moved] = n
    if tangents is not None:
        t = (jac @ tangents[moved, :3, None])[:, :, 0]
        tangents[moved, :3] = unit(t - n * (t * n).sum(1, keepdims=True))
