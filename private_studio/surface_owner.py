"""Transport observed colors along connected faces without averaging materials."""

import numpy as np
import trimesh
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra
from scipy.spatial import cKDTree


def transport(mesh, ids, points, colors, observed, holes):
    if np.any(observed & holes):
        raise ValueError("Ambiguous paint mask")
    values = colors.copy()
    changed = np.zeros(len(ids), bool)
    if not observed.any() or not holes.any():
        return values, changed
    vertices, index = np.unique(mesh.vertices, axis=0, return_inverse=True)
    geom = trimesh.Trimesh(vertices, index.ravel()[mesh.faces], process=False)
    parts = np.asarray(
        mesh.vertex_attributes.get("_PART_ID", np.zeros(len(mesh.vertices)))
    ).ravel()[mesh.faces]
    if (parts != parts[:, :1]).any():
        raise ValueError("Ambiguous part")
    a, b = geom.face_adjacency.T
    valid = parts[a, 0] == parts[b, 0]
    a, b = a[valid], b[valid]
    centers = geom.triangles_center
    bend = 1 - (geom.face_normals[a] * geom.face_normals[b]).sum(1).clip(-1, 1)
    cost = np.maximum(np.linalg.norm(centers[a] - centers[b], axis=1), 1e-10) * (
        1 + 6 * bend
    )
    n = len(mesh.faces)
    graph = coo_matrix((cost, (a, b)), shape=(n, n)).tocsr()
    seeds = np.unique(ids[observed])
    distance, _, owner = dijkstra(
        graph, directed=False, indices=seeds, min_only=True, return_predecessors=True
    )
    target = np.flatnonzero(holes & np.isfinite(distance[ids]))
    if not len(target):
        return values, changed
    # Separate donor faces in a fourth dimension larger than the entire model.
    scale = np.linalg.norm(mesh.extents) * 2
    src = np.flatnonzero(observed)
    tree = cKDTree(np.column_stack([points[src], ids[src] * scale]))
    _, match = tree.query(np.column_stack([points[target], owner[ids[target]] * scale]))
    if not np.array_equal(ids[src[match]], owner[ids[target]]):
        raise ValueError("Invalid donor")
    values[target] = colors[src[match]]
    changed[target] = True
    return values, changed
