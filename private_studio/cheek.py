"""Measure facial distortion in pixel-equivalent depth under fixed cameras."""

import numpy as np


def chord(depth, valid, step, axis):
    """Inward sag relative to a chord on the visible face; ignore invalid samples."""
    if not 0 < step < min(valid.shape) // 2 or depth.shape != valid.shape:
        raise ValueError("Invalid chord")
    a = np.roll(depth, step, axis)
    b = np.roll(depth, -step, axis)
    keep = valid & np.roll(valid, step, axis) & np.roll(valid, -step, axis)
    edges = np.swapaxes(keep, 0, axis)
    edges[:step] = False
    edges[-step:] = False
    return np.where(keep, np.maximum((a + b) / 2 - depth, 0), np.nan)


def compare(before, after, matrix, eyes):
    eyes = np.array(eyes)
    span = np.linalg.norm(eyes[1] - eyes[0])
    if span < 10 or not np.isfinite(eyes).all():
        raise ValueError("No eye baseline")
    y, x = np.indices(before.shape[:2])
    cx, cy = eyes.mean(0)
    x = np.abs(x - cx) / span
    y = (y - cy) / span
    valid = (before[:, :, 3] > 0.5) & (after[:, :, 3] > 0.5)
    muzzle = (x <= 0.21) & (y >= 0.15) & (y <= 0.49)
    cheeks = (x >= 0.25) & (x < 0.78) & (y >= -0.08) & (y <= 0.48)
    if any(not m.any() or valid[m].mean() < 0.9 for m in (muzzle, cheeks)):
        raise ValueError("Incomplete facial surface")
    original, revised = [
        (s[:, :, :3] @ (-matrix[2, :3])) * 256 for s in (before, after)
    ]
    delta = abs(revised - original)
    sag = []
    for axis in [0, 1]:
        a, b = [
            chord(d, valid, int(round(span * 0.18)), axis) for d in (original, revised)
        ]
        values = (b - a)[cheeks]
        values = values[np.isfinite(values)]
        if not len(values):
            raise ValueError("Incomplete cheek")
        sag.append(float(np.percentile(np.maximum(values, 0), 95)))
    return dict(muzzle_max=float(delta[muzzle & valid].max()), inward_p95=max(sag))


def check(reference, trial):
    reasons = []
    if trial["muzzle_max"] > 1:
        reasons.append("muzzle")
    if trial["inward_p95"] > 1:
        reasons.append("cheeks")
    if min(trial["iou"][r] - v for r, v in reference["iou"].items()) < -0.002:
        reasons.append("outline")
    if sum(trial["iou"].values()) < sum(reference["iou"].values()):
        reasons.append("mean")
    if not all(
        b is not None and a is not None and b < a
        for a, b in zip(reference["errors"], trial["errors"], strict=True)
    ):
        reasons.append("eyes")
    return reasons


def safe_fraction(vertices, faces, proposed):
    """All displacements are parallel. Signed area is affine in their multiplier."""

    def area(points):
        v = points[faces]
        return np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0])

    a, b = area(vertices), area(proposed)
    powers = np.sum(a * a, axis=1)
    if not len(a) or np.any(powers <= 0) or not np.isfinite([a, b]).all():
        raise ValueError("Invalid reference triangles")
    ratio = float(np.min(np.sum(b * a, axis=1) / powers))
    # Retain at least a tenth of each face's original projected area.
    return 1.0 if ratio >= 0.1 else 0.9 / (1 - ratio)


def constrain(mesh, plan, front, matrix, centers):
    from .eye_depth import transform
    from .eye_rays import depths_for

    vertices, _ = transform(mesh.vertices, plan, "rim")
    gain = safe_fraction(mesh.vertices, mesh.faces, vertices)
    test = mesh.copy()
    test.vertices = mesh.vertices + gain * (vertices - mesh.vertices)
    surface = depths_for(test, {"front": matrix})["front"]
    risk = compare(front, surface, matrix, centers)
    # Frontal projection is invariant. Check final depth after reloading anyway.
    return gain * min(1.0, 0.95 / max(1e-6, *risk.values()))
