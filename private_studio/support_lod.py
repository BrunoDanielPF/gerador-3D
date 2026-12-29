"""Carry one static support correction and its paint to existing LOD UV layouts."""

import numpy as np
from PIL import Image
import trimesh
from scipy.spatial import cKDTree
from scipy.ndimage import distance_transform_edt
from app.texturing import rasterize_uv


def transfer_vertices(master, global_mesh, adjusted, target, strength=1):
    if not 0 < strength <= 1:
        raise ValueError("Invalid transfer strength")
    if any(not np.array_equal(master.faces, m.faces) for m in [global_mesh, adjusted]):
        raise ValueError("Changed topology")
    ratio = global_mesh.extents / master.extents
    offset = global_mesh.bounds[0] - master.bounds[0] * ratio
    if not np.allclose(
        master.vertices * ratio + offset, global_mesh.vertices, atol=1e-5
    ):
        raise ValueError("Invalid global transform")
    xyz = target.vertices * ratio + offset
    delta = adjusted.vertices - global_mesh.vertices
    if np.any(delta):
        # Evaluate residuals at the same locations on the undeformed source.
        tree = cKDTree(master.triangles_center)
        pts = target.vertices
        indices = tree.query(pts, k=min(16, len(master.faces)))[1].reshape(len(pts), -1)
        tri = master.triangles[indices]
        closest = trimesh.triangles.closest_point(
            tri.reshape(-1, 3, 3), np.repeat(pts, indices.shape[1], axis=0)
        ).reshape(*indices.shape, 3)
        dist = np.linalg.norm(closest - pts[:, None], axis=2)
        row = np.arange(len(pts))
        j = dist.argmin(1)
        if dist[row, j].max() > 0.03 * master.extents.max():
            raise ValueError("Distant surface")
        weights = trimesh.triangles.points_to_barycentric(tri[row, j], closest[row, j])
        xyz += strength * np.einsum(
            "ij,ijk->ik", weights, delta[master.faces[indices[row, j]]]
        )
    mesh = target.copy()
    mesh.vertices = xyz
    area = mesh.area_faces / np.maximum(target.area_faces, 1e-12)
    facing = (mesh.face_normals * target.face_normals).sum(1)
    if (
        not np.isfinite(xyz).all()
        or facing.min() < 0.55
        or area.min() < 0.4
        or area.max() > 2.5
    ):
        raise ValueError("Fold risk")
    return mesh


def guarded_transfer(master, global_mesh, adjusted, target):
    for strength in (1, 0.75, 0.5, 0.25):
        try:
            return transfer_vertices(
                master, global_mesh, adjusted, target, strength
            ), strength
        except ValueError as exc:
            if str(exc) != "Fold risk" or strength == 0.25:
                raise


def samples(mesh):
    tex = np.asarray(mesh.visual.material.baseColorTexture.convert("RGB"))[::-1]
    if tex.shape[0] != tex.shape[1]:
        raise ValueError("Expected square atlas")
    p, n = rasterize_uv(
        mesh, mesh.faces, mesh.visual.uv, np.arange(len(mesh.vertices)), len(tex)
    )
    mask = p[:, :, 3] > 0.5
    normals = n[mask, :3]
    normals /= np.maximum(1e-8, np.linalg.norm(normals, axis=1, keepdims=True))
    return mask, p[mask, :3], normals, tex[mask]


def features(points, normals, span):
    if span <= 0 or len(points) != len(normals):
        raise ValueError("Invalid samples")
    return np.column_stack((points / span, 0.008 * normals))


class PaintTransfer:
    def __init__(self, mesh):
        _, xyz, n, self.rgb = samples(mesh)
        self.span = mesh.extents.max()
        self.tree = cKDTree(features(xyz, n, self.span))

    def apply(self, target):
        mask, xyz, n, _ = samples(target)
        distances, ids = self.tree.query(features(xyz, n, self.span), workers=2)
        if not np.isfinite(distances).all() or distances.max() > 0.04:
            raise ValueError("Distant paint")
        image = np.zeros((*mask.shape, 3), np.uint8)
        image[mask] = self.rgb[ids]
        nearest = distance_transform_edt(
            ~mask, return_distances=False, return_indices=True
        )
        target.visual.material.baseColorTexture = Image.fromarray(
            image[tuple(nearest)][::-1]
        )
        return float(np.quantile(distances, 0.99))
