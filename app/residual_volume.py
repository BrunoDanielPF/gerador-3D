"""Closed additions from silhouette residuals with per-component colour evidence."""

import cv2
import numpy as np
import trimesh
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
from skimage.measure import marching_cubes
from .component_depth import project


def ownership(ids, reference):
    """Extend visible IDs only to nearby foreground in the reference."""
    distance, nearest = ndi.distance_transform_edt(ids == 0, return_indices=True)
    out = ids[tuple(nearest)]
    out[(distance > len(ids) * 0.12) | ~reference] = 0
    return out


def hull(field, origin, step):
    if not field.any():
        return None
    smooth = ndi.gaussian_filter(np.pad(field.astype("f4"), 2), 0.65)
    if smooth.max() <= 0.42:
        return None
    v, f, _, _ = marching_cubes(smooth, 0.42, allow_degenerate=False)
    obj = trimesh.Trimesh(origin + (v - 2) * step, f)
    obj.fix_normals(multibody=True)
    return obj if obj.is_volume and obj.body_count == 1 else None


def carve(obj, names, labels, cameras, refs, ids, resolution=104):
    """Return attached, independently meshed islands supported by different axes."""
    if len(cameras) != 8 or set(cameras) != set(refs) or set(ids) != set(refs):
        raise ValueError("Eight corresponding views required")
    step = max(obj.extents) / resolution
    origin = obj.bounds[0] - step * 10
    shape = np.ceil(obj.extents / step).astype(int) + 21
    coords = np.indices(shape, dtype=np.int16).reshape(3, -1).T
    support = []
    for role, (_, matrix) in cameras.items():
        target = refs[role][:, :, 3] > 127
        size = len(target)
        safe = cv2.erode(target.astype("uint8"), np.ones((3, 3), "uint8"))
        xy = project(origin + coords * step, matrix, size)
        x, y = xy.astype(int).clip(0, size - 1).T
        keep = (safe[y, x] > 0) & ((xy >= 0) & (xy < size)).all(1)
        coords = coords[keep]
        support.append(ownership(ids[role], target))
    if not len(coords):
        return
    xyz = origin + coords * step
    dist, index = cKDTree(obj.vertices).query(xyz)
    owner = labels[index]
    votes = np.zeros((len(coords), 8), bool)
    colors = np.zeros((len(coords), 8, 3), "f4")
    for i, (role, (_, matrix)) in enumerate(cameras.items()):
        x, y = project(xyz, matrix, size).astype(int).T
        votes[:, i] = (ids[role][y, x] == 0) & (support[i][y, x] == owner)
        colors[:, i] = refs[role][y, x, :3]
    # Opposite views alone do not triangulate a component.
    rays = np.array([c[0]["position"] for c in cameras.values()]) - obj.bounds.mean(0)
    rays /= np.linalg.norm(rays, axis=1, keepdims=True)
    compatible = np.abs(rays @ rays.T) < 0.91
    seed = (votes & (votes @ compatible)).any(1) & (dist < 9 * step)
    for label in np.unique(owner[seed]):
        eligible = (owner == label) & (dist < 9 * step)
        seeds = eligible & seed
        grid = np.zeros(shape, bool)
        grid[tuple(coords[seeds].T)] = True
        regions, count = ndi.label(grid, np.ones((3, 3, 3)))
        sizes = np.bincount(regions.ravel())
        for region in np.argsort(-sizes[1:])[:6] + 1:
            if sizes[region] < 10:
                continue
            active = regions[tuple(coords.T)] == region
            # Connect the observed residual to an actual vertex of its parent.
            src = coords[active]
            end = np.rint((obj.vertices[index[active]] - origin) / step).astype(int)
            field = np.zeros(shape, bool)
            for t in np.linspace(0, 1, 12):
                field[tuple(np.rint(src * (1 - t) + end * t).astype(int).T)] = True
            field = ndi.binary_dilation(field)
            ok = field[tuple(coords.T)] & eligible
            field[:] = False
            field[tuple(coords[ok].T)] = True
            if not field[tuple(end.T)].any():
                continue
            lo = coords[ok].min(0)
            hi = coords[ok].max(0) + 1
            part = hull(field[tuple(map(slice, lo, hi))], origin + lo * step, step)
            if part is None:
                continue
            parent = obj.vertices[index[active]]
            # Require actual intersection, not merely adjoining grid cells.
            density = ndi.gaussian_filter(
                np.pad(field[tuple(map(slice, lo, hi))].astype("f4"), 2), 0.65
            )
            if not (
                ndi.map_coordinates(
                    density,
                    ((parent - origin) / step - lo + 2).T,
                    order=1,
                    mode="constant",
                )
                > 0.65
            ).any():
                continue
            samples = np.nanmedian(
                np.where(votes[active, :, None], colors[active], np.nan), axis=1
            )
            near = cKDTree(xyz[active]).query(part.vertices, k=5)[1]
            part.visual.vertex_colors = np.uint8(np.median(samples[near], axis=1))
            yield names[label - 1], part, int(sizes[region]), int(
                votes[active].any(0).sum()
            )


def overlaps(a, b):
    # Reject even partial bounding-box intersections between proposed additions.
    return bool(
        np.all(
            np.minimum(a.bounds[1], b.bounds[1]) > np.maximum(a.bounds[0], b.bounds[0])
        )
    )
