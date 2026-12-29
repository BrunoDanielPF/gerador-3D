"""Use additional camera observations only on confirmed holes in a texture."""

import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt
from app.local_paint import recorded_paint_masks
from app.reference_views import ReferenceSetSampler
from app.texturing import rasterize_uv
from .paint import FALLBACK


def admissible(rgb, seen, missing, protected, diagonal):
    if any(
        mask.shape != rgb.shape[:2] or mask.dtype != bool
        for mask in (seen, missing, protected, diagonal)
    ):
        raise ValueError("Expected aligned boolean masks")
    return missing & ~seen & ~protected & diagonal & np.all(rgb == FALLBACK, axis=2)


def parallel_cameras(mesh, job, *, fitted=None):
    from .silhouette import align
    from app.turnaround import CANONICAL_AZIMUTHS

    if fitted is None:
        fitted = align(mesh, job, 512)
    result = {}
    for role in CANONICAL_AZIMUTHS:
        matrix, ref = fitted[role]
        eye = (
            mesh.bounds.mean(0)
            - matrix[2, :3] / np.linalg.norm(matrix[2, :3]) * mesh.extents.max() * 1e5
        )
        result[role] = (
            Image.fromarray(ref),
            dict(position=eye, projection_enabled=True),
            matrix,
        )
    return result


def project(
    mesh,
    cameras,
    conflicts,
    *,
    spread=False,
    compare_transport=False,
    retain_mask=False,
):
    if (compare_transport or retain_mask) and not spread:
        raise ValueError("Comparison requires diffusion")
    names = list(cameras)
    if (
        len(names) != 8
        or set(names[:4]) != {"front", "left", "right", "back"}
        or set(names[4:]) != {"front_left", "front_right", "back_left", "back_right"}
    ):
        raise ValueError("Invalid camera set")
    old = np.asarray(mesh.visual.material.baseColorTexture.convert("RGB"))[::-1]
    seen, missing, protected = recorded_paint_masks(conflicts[::-1])
    if old.shape != conflicts.shape or old.shape[0] != old.shape[1]:
        raise ValueError("Incompatible observation map")
    pos, norm = rasterize_uv(
        mesh,
        mesh.faces,
        mesh.visual.uv,
        np.arange(len(mesh.vertices)),
        len(old),
        record_faces=spread,
    )
    surface = pos[:, :, 3] > 0.5
    points = pos[surface, :3]
    normals = np.nan_to_num(norm[surface, :3], nan=0, posinf=0, neginf=0)
    normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-8)
    dist, nearest = distance_transform_edt(~surface, return_indices=True)
    variants = {}
    stats = {}
    for size in (4, 8):
        sampler = ReferenceSetSampler(mesh, {k: cameras[k] for k in names[:size]})
        colors = (sampler.sample_surface(points, normals).clip(0, 1) * 255).astype(
            np.uint8
        )
        tex = np.zeros_like(old)
        tex[surface] = colors
        tex = tex[tuple(nearest)]
        variants[str(size)] = Image.fromarray(tex[::-1])
        stats[str(size)] = int((~sampler.last_observed).sum())
        if size == 4:
            initial = sampler.last_observed.copy()
    if (initial & ~sampler.last_observed).any():
        raise ValueError("Lost cardinal coverage")
    diagonal = np.zeros_like(surface)
    diagonal[surface] = (sampler.last_labels >= 4) & ~initial
    permitted = admissible(old, seen, missing, protected, diagonal)
    padding = (~surface) & (dist <= 8) & permitted[tuple(nearest)]
    mask = permitted | admissible(old, seen, missing, protected, padding)
    revised = old.copy()
    revised[mask] = tex[mask]
    variants["limited"] = Image.fromarray(revised[::-1])
    if spread:
        from .paint import diffuse

        ids = np.rint(norm[surface, 3] - 1).astype(int)
        if compare_transport:
            from .surface_owner import transport
            from .paint import unsupported_prior

            absent = ~sampler.last_observed
            owned, reached = transport(
                mesh, ids, points, colors, sampler.last_observed, absent
            )
            tex[surface] = owned
            variants["transport"] = Image.fromarray(tex[tuple(nearest)][::-1])
            stats["unreachable"] = int((absent & ~reached).sum())
            stats["unsupported"] = unsupported_prior(
                {k: np.asarray(v[0]) for k, v in cameras.items()}
            )
            for method, pixels in (("original", old[surface]), ("transport", owned)):
                matches = np.all(pixels == FALLBACK, axis=1)
                stats[method + "_prior"] = int(matches.sum())
                stats[method + "_missing_prior"] = int(
                    (
                        matches
                        & missing[surface]
                        & ~protected[surface]
                        & ~seen[surface]
                    ).sum()
                )
        values, linked = diffuse(mesh, ids, colors.astype(float), sampler.last_observed)
        use = linked & ~sampler.last_observed
        colors[use] = np.rint(values[use]).clip(0, 255).astype(np.uint8)
        if compare_transport:
            stats["spread_prior"] = int(np.all(colors == FALLBACK, axis=1).sum())
            if not np.array_equal(
                colors[~absent], owned[~absent]
            ) or not np.array_equal(reached, use):
                raise ValueError("Inconsistent surface controls")
        tex[surface] = colors
        variants["spread"] = Image.fromarray(tex[tuple(nearest)][::-1])
        isolated = ~sampler.last_observed & ~linked
        stats["unlinked"] = int(isolated.sum())
        if retain_mask:
            # Preserve the same UV owner in the padding used by texture filtering.
            mask = np.zeros_like(surface)
            mask[surface] = isolated
            variants["isolated"] = Image.fromarray(mask[tuple(nearest)][::-1])
    stats.update(
        surface=int(surface.sum()),
        changed=int(permitted.sum()),
        replaced=int(((sampler.last_labels >= 4) & initial).sum()),
    )
    return variants, stats
