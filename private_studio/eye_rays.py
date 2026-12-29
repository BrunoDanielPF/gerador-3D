"""Compare unconstrained eye rays with points visible on the original mesh."""

import numpy as np
from scipy.optimize import linprog
from .eye_band import project


def tracks(group, transforms):
    result = [{}, {}]
    for role, items in group.items():
        scale, offset = transforms[role]
        for i, item in enumerate(items):
            # Positive camera azimuth exposes the +X side of the face.
            index = i if len(items) == 2 else int(role.endswith("left"))
            xy = scale * np.asarray(item["center"]) + offset
            half = scale * np.array(item["box"][2:]) / 2 + 1
            result[index][role] = (xy, half)
    return result


def minimax(targets, matrices):
    """Smallest common multiplier on the per-axis radii, ignoring the mesh."""
    a = []
    b = []
    for role, (xy, radius) in targets.items():
        matrix = matrices[role]
        a.extend(matrix[:2, :3] * np.array([[256], [-256]]) / radius[:, None])
        b.extend((xy - project(np.zeros(3), matrix)) / radius)
    a = np.array(a)
    if np.linalg.matrix_rank(a) < 3:
        raise ValueError("Insufficient parallax")
    both = np.vstack((a, -a))
    fit = linprog(
        [0, 0, 0, 1],
        A_ub=np.column_stack((both, -np.ones(len(both)))),
        b_ub=np.r_[b, -np.array(b)],
        bounds=[(None, None)] * 3 + [(0, None)],
    )
    if not fit.success:
        raise ValueError("Eye fit failed")
    return fit.x[:3], float(fit.fun)


def surface(targets, matrices, depths, *, robust=False):
    # Search the frontal surface, including pixels outside the desired stroke.
    front = depths["front"]
    y, x = np.nonzero(front[:, :, 3] > 0.5)
    xy, radius = targets["front"]
    near = np.max(np.abs(np.column_stack((x, y)) - xy), axis=1) <= max(
        36, 4 * max(radius)
    )
    xyz = front[y[near], x[near], :3]
    for role, (center, half) in targets.items():
        if not len(xyz):
            return None
        matrix = matrices[role]
        uv = project(xyz, matrix)
        ij = np.rint(uv).astype(int)
        valid = np.all((ij >= 0) & (ij < 512), axis=1)
        i, j = ij[valid].T
        visible = depths[role][j, i]
        xyz = xyz[valid]
        # A first surface farther than two image pixels in depth occludes the point.
        delta = np.abs((visible[:, :3] - xyz) @ matrix[2, :3]) * 256
        xyz = xyz[(visible[:, 3] > 0.5) & (delta <= 2)]
    if not len(xyz):
        return None
    costs = np.array(
        [
            np.max(np.abs(project(xyz, matrices[r]) - c) / h, axis=1)
            for r, (c, h) in targets.items()
        ]
    )
    if robust:
        # Let one displaced or partially occluded profile lose influence.
        weights = np.array([2 if r == "front" else 1 for r in targets])
        idx = np.argmin(weights @ np.log1p(costs**2))
    else:
        idx = np.argmin(costs.max(0))
    return xyz[idx], float(costs[:, idx].max())


def measure(targets, matrices, depths):
    free, lower = minimax(targets, matrices)
    candidate = surface(targets, matrices, depths)
    state = "inconsistent_views" if lower > 1 + 1e-6 else "surface_unconfirmed"
    fixed = None
    if candidate is not None:
        point, error = candidate
        if error <= 1 and state != "inconsistent_views":
            state = "supported"
        fixed = dict(xyz=point.tolist(), error=error)
    return dict(
        state=state,
        free=dict(xyz=free.tolist(), error=lower),
        surface=fixed,
        views=list(targets),
    )


def depths_for(mesh, matrices):
    from app.texturing import SurfaceRenderer

    renderer = SurfaceRenderer(mesh)
    try:
        return {r: renderer.render(m, 512, positions=True) for r, m in matrices.items()}
    finally:
        renderer.close()


def inspect(mesh, folder, group):
    from .silhouette import align

    transforms = {}
    cameras = align(mesh, folder, 512, transforms=transforms)
    matrices = {r: cameras[r][0] for r in group}
    depths = depths_for(mesh, matrices)
    return [measure(t, matrices, depths) for t in tracks(group, transforms)]
