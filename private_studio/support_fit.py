"""Static support registration using eight silhouettes, independent of RGB."""

import numpy as np
from scipy.optimize import least_squares
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from .ground import solid
from .silhouette import align


def supports(mesh):
    body = solid(mesh).rotate((90, 0, 0))
    for fraction in [0.05, 0.12, 0.2, 0.26]:
        section = body.slice(mesh.bounds[0, 1] + mesh.extents[1] * fraction)
        if section.num_contour() != 4 or len(section.decompose()) != 4:
            return None
    xyz, inv = np.unique(mesh.vertices, axis=0, return_inverse=True)
    inv = inv.ravel()
    height = (xyz[:, 1] - mesh.bounds[0, 1]) / mesh.extents[1]
    edges = inv[mesh.edges_unique]
    edges = edges[(height[edges] < 0.26).all(1)]
    graph = coo_matrix((np.ones(len(edges)), edges.T), shape=(len(xyz),) * 2)
    _, labels = connected_components(graph, directed=False)
    ids = np.unique(labels[height < 0.05])
    if len(ids) != 4 or any(height[labels == i].max() < 0.18 for i in ids):
        return None
    return [np.flatnonzero(labels[inv] == i) for i in ids]


def fit_aspect(points, bases, ratios):
    if len(bases) != 8 or not np.isfinite(ratios).all() or np.min(ratios) <= 0:
        raise ValueError("Invalid aspect evidence")

    def residual(q):
        scaled = points * [q[0], 1, q[1]]
        dims = np.array([np.ptp(scaled @ b.T, axis=0) for b in bases])
        return np.log(dims[:, 0] / dims[:, 1] / ratios)

    return least_squares(
        residual,
        [1.0, 1.0],
        bounds=(0.82, 1.18),
        loss="soft_l1",
        f_scale=0.02,
        max_nfev=20,
    ).x


def interval(row, x):
    if not 0 <= x < len(row) or not row[x]:
        return None
    boundary = np.where(~np.r_[False, row, False])[0]
    j = np.searchsorted(boundary, x + 1)
    return boundary[j - 1], boundary[j] - 2


def shift(obs, extent):
    if len(obs) < 3:
        return None
    axis, delta, scale = map(np.array, zip(*obs))
    if np.linalg.eigvalsh(axis.T @ axis).min() < 0.45:
        return None
    bound = extent * 0.045
    fit = least_squares(
        lambda q: axis @ q - delta,
        [0.0, 0.0],
        bounds=(-bound, bound),
        loss="soft_l1",
        f_scale=extent * 0.006,
    )
    return fit.x, float(np.clip(np.median(scale), 0.84, 1.16))


def deform(mesh, groups, folder):
    views = align(mesh, folder, 512)
    ratios = []
    bases = []
    for matrix, ref in views.values():
        y, x = np.where(ref[:, :, 3] > 127)
        ratios.append(np.ptp(x) / np.ptp(y))
        bases.append(matrix[:2, :3])
    q = fit_aspect(mesh.vertices, bases, ratios)
    scaled = mesh.copy()
    scaled.vertices = (mesh.vertices - mesh.bounds.mean(0)) * [
        q[0],
        1,
        q[1],
    ] + mesh.bounds.mean(0)
    scaled.apply_scale(mesh.extents.max() / scaled.extents.max())
    views = align(scaled, folder, 512)
    candidate = scaled.copy()
    report = {"aspect": q.tolist(), "limbs": []}
    xyz = scaled.vertices.copy()
    h = (xyz[:, 1] - scaled.bounds[0, 1]) / scaled.extents[1]
    for ids in groups:
        low = ids[(h[ids] > 0.055) & (h[ids] < 0.165)]
        if len(low) < 5:
            report["limbs"].append(None)
            continue
        center = xyz[low].mean(0)
        observations = []
        for matrix, ref in views.values():
            xy = (xyz[low] @ matrix[:2, :3].T + matrix[:2, 3]) * [256, -256] + 255.5
            x, y = np.rint(xy.mean(0)).astype(int)
            if not 0 <= y < 512:
                continue
            run = interval(ref[y, :, 3] > 127, x)
            if run is None:
                continue
            left, right = run
            lo, hi = np.percentile(xy[:, 0], [3, 97])
            if hi - lo < 4 or not 0.55 < (right - left) / (hi - lo) < 1.65:
                continue
            axis = matrix[0, [0, 2]] * 256
            factor = np.linalg.norm(axis)
            observations.append(
                (
                    axis / factor,
                    (left + right - lo - hi) / 2 / factor,
                    (right - left) / (hi - lo),
                )
            )
        result = shift(observations, scaled.extents.max())
        if result is None:
            report["limbs"].append(None)
            continue
        offset, width = result
        report["limbs"].append(
            dict(views=len(observations), offset=offset.tolist(), width=width)
        )
        fade = np.clip((0.26 - h[ids]) / 0.125, 0, 1)
        fade = fade * fade * (3 - 2 * fade)
        change = (xyz[ids][:, [0, 2]] - center[[0, 2]]) * (width - 1) + offset
        xyz[np.ix_(ids, [0, 2])] += change * fade[:, None]
    for strength in (1, 0.5, 0.25):
        candidate.vertices = scaled.vertices + (xyz - scaled.vertices) * strength
        ratio = candidate.area_faces / np.maximum(1e-12, scaled.area_faces)
        aligned = (candidate.face_normals * scaled.face_normals).sum(1)
        if (
            ratio.min() >= 0.45
            and ratio.max() <= 2
            and aligned.min() >= 0.55
            and all(report["limbs"])
        ):
            report["strength"] = strength
            return scaled, candidate, report
    return scaled, None, report
