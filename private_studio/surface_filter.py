"""Experimental filtering confined to previously repaired surface samples."""

import numpy as np
from scipy.ndimage import distance_transform_edt
from scipy.spatial import cKDTree
from PIL import Image
from app.texturing import rasterize_uv
from app.local_paint import recorded_paint_masks
from .paint import FALLBACK


def smooth(points, normals, parts, rgb, allowed, radius):
    """Do not borrow across parts, folded surfaces or high-contrast boundaries."""
    out = rgb.copy()
    for part in np.unique(parts[allowed]):
        src = np.flatnonzero(parts == part)
        target = src[allowed[src]]
        if len(src) < 6:
            continue
        tree = cKDTree(points[src])
        for start in range(0, len(target), 8192):
            idx = target[start : start + 8192]
            d, near = tree.query(points[idx], k=min(32, len(src)))
            ids = src[near]
            aligned = np.einsum("ijk,ik->ij", normals[ids], normals[idx]) > 0.85
            colors = rgb[ids].astype("f")
            diff = np.abs(colors - rgb[idx, None]).max(2)
            weight = (
                (d < radius) * aligned * (diff < 65) * np.exp(-2 * (d / radius) ** 2)
            )
            total = weight.sum(1)
            accepted = total > 3
            values = np.einsum("ij,ijk->ik", weight, colors) / np.maximum(
                1, total[:, None]
            )
            out[idx[accepted]] = np.rint(values[accepted]).clip(0, 255).astype("uint8")
    return out


def clear_regions(mesh, folder, points):
    """Require two flat observations and veto any visible source edge."""
    import cv2
    from app.texturing import SurfaceRenderer
    from .silhouette import align

    flat = np.zeros(len(points), int)
    veto = np.zeros(len(points), bool)
    renderer = SurfaceRenderer(mesh, clay=True)
    try:
        for matrix, ref in align(mesh, folder, 512).values():
            depth = renderer.render(matrix, 512, positions=True)
            xy = (points @ matrix[:2, :3].T + matrix[:2, 3]) * [256, -256] + 255.5
            x, y = np.rint(xy).astype(int).clip(0, 511).T
            visible = (depth[y, x, 3] > 0.5) & (
                np.linalg.norm(depth[y, x, :3] - points, axis=1)
                < mesh.extents.max() * 0.009
            )
            kernel = np.ones((11, 11), "uint8")
            span = cv2.dilate(ref, kernel) - cv2.erode(ref, kernel)
            uniform = (span[y, x].max(1) < 30) & (ref[y, x, 3] > 240)
            veto |= visible & ~uniform
            flat += visible & uniform
    finally:
        renderer.close()
    return (flat >= 2) & ~veto


def filtered(mesh, anchor, diagnostic, *, protect=False):
    tex = np.array(anchor.convert("RGB"))[::-1]
    original = np.asarray(mesh.visual.material.baseColorTexture.convert("RGB"))[::-1]
    with Image.open(diagnostic) as im:
        _, missing, protected = recorded_paint_masks(
            np.asarray(im.convert("RGB"))[::-1]
        )
    pos, norm = rasterize_uv(
        mesh,
        mesh.faces,
        mesh.visual.uv,
        np.arange(len(mesh.vertices)),
        len(tex),
        record_faces=True,
    )
    surface = pos[:, :, 3] > 0.5
    ids = np.rint(norm[surface, 3] - 1).astype(int)
    parts = np.asarray(
        mesh.vertex_attributes.get("_PART_ID", np.zeros(len(mesh.vertices)))
    ).ravel()[mesh.faces]
    if np.any(parts != parts[:, :1]):
        raise ValueError("Ambiguous part")
    changed = (tex != original).any(2)
    allowed = missing & ~protected & (original == FALLBACK).all(2)
    if np.any(changed & surface & ~allowed):
        raise ValueError("Unexpected edit")
    xyz = pos[surface, :3]
    n = norm[surface, :3]
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-8)
    editable = changed[surface]
    if protect:
        editable[editable] = clear_regions(
            mesh, diagnostic.parent.parent, xyz[editable]
        )
    previous = tex.copy()
    tex[surface] = smooth(
        xyz,
        n,
        parts[ids, 0],
        tex[surface],
        editable,
        mesh.extents.max() * 0.013,
    )
    distance, nearest = distance_transform_edt(~surface, return_indices=True)
    donors = (tex != previous).any(2) if protect else changed
    border = changed & ~surface & (distance <= 8) & donors[tuple(nearest)]
    tex[border] = tex[nearest[0, border], nearest[1, border]]
    return Image.fromarray(tex[::-1])
