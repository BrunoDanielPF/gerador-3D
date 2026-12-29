"""Experimental support-plane recovery for static meshes with a thin false base."""

import numpy as np
import trimesh
from .silhouette import geometry


def level(areas, counts):
    """Reject wide plinths, gradual tapers and single supports."""
    a = np.asarray(areas, dtype=float)
    n = np.asarray(counts)
    if (
        a.shape != (24,)
        or n.shape != a.shape
        or not np.isfinite(a).all()
        or np.min(a) <= 0
    ):
        return None
    for i in range(4, 17):
        floor = a[i : i + 5]
        if (
            floor.min() > 4 * a[i - 3 : i].max()
            and floor.min() > 0.84 * floor.max()
            and n[i] >= 3
            and np.all(n[i : i + 5] == n[i])
        ):
            return i
    return None


def solid(mesh):
    import manifold3d as md

    props = np.column_stack([mesh.vertices, mesh.visual.uv]).astype("f")
    _, unique, labels = np.unique(
        props[:, :3], axis=0, return_index=True, return_inverse=True
    )
    targets = unique[labels.ravel()]
    source = np.flatnonzero(targets != np.arange(len(props)))
    raw = md.Mesh(
        props,
        np.array(mesh.faces, dtype="uint32"),
        source.astype("uint32"),
        targets[source].astype("uint32"),
    )
    body = md.Manifold(raw)
    if body.is_empty() or body.volume() <= 0:
        raise ValueError("Invalid solid")
    return body


def propose(mesh):
    body = solid(mesh)
    vertical = body.rotate((90, 0, 0))
    heights = mesh.bounds[0, 1] + mesh.extents[1] * np.arange(1, 25) * 0.005
    sections = [vertical.slice(h) for h in heights]
    areas = [s.area() for s in sections]
    counts = [s.num_contour() for s in sections]
    i = level(areas, counts)
    if i is None:
        return None
    # Each foot must form an independent filled region, with no holes.
    if any(len(s.decompose()) != counts[i] for s in sections[i : i + 5]):
        return None
    height = heights[i]
    trimmed = body.trim_by_plane((0, 1, 0), height)
    ratio = trimmed.volume() / body.volume()
    if not 0.99 <= ratio < 1 or len(trimmed.decompose()) != len(body.decompose()):
        return None
    data = trimmed.to_mesh()
    xyz = np.array(data.vert_properties[:, :3])
    uv = np.array(data.vert_properties[:, 3:5])
    faces = np.array(data.tri_verts, dtype=int)
    cap = (np.abs(xyz[faces, 1] - height) < 1e-6).all(axis=1)
    if not cap.any() or not np.isfinite(uv).all():
        return None
    # Reuse a local material sample for each sole. Duplicate only cap corners.
    top = faces[~cap]
    bottom = faces[cap]
    contact = xyz[bottom].mean(1)
    nearby = np.flatnonzero(
        (xyz[:, 1] > height + 1e-5) & (xyz[:, 1] < height + 0.09 * mesh.extents[1])
    )
    if not len(nearby):
        # Long faces may have only the newly intersected rim near the plane.
        # Use UVs of the side triangles, never the artificial cap.
        edge = np.unique(top)
        nearby = edge[np.abs(xyz[edge, 1] - height) < 1e-6]
        if not len(nearby):
            return None
    from scipy.spatial import cKDTree

    donors = nearby[cKDTree(xyz[nearby]).query(contact)[1]]
    top_uv = uv.copy()
    xyz = np.vstack([xyz, xyz[bottom].reshape(-1, 3)])
    uv = np.vstack([top_uv, np.repeat(uv[donors], 3, axis=0)])
    faces = np.vstack([top, np.arange(len(top_uv), len(uv)).reshape(-1, 3)])
    xyz[:, 1] -= height - mesh.bounds[0, 1]
    candidate = trimesh.Trimesh(
        xyz,
        faces,
        process=False,
        visual=trimesh.visual.TextureVisuals(uv=uv, material=mesh.visual.material),
    )
    candidate.remove_unreferenced_vertices()
    welded = geometry(candidate)
    if not welded.is_volume or welded.body_count != geometry(mesh).body_count:
        return None
    return candidate, dict(
        height=float(height),
        volume_retained=float(ratio),
        supports=int(counts[i]),
        triangles=len(faces),
    )
