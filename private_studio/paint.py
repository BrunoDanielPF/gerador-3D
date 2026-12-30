"""Recover unobserved paint with surface diffusion and flat-region votes."""

import numpy as np
from PIL import Image
import trimesh
from scipy.ndimage import distance_transform_edt
from scipy.sparse import coo_matrix, diags
from scipy.sparse.csgraph import connected_components
from scipy.sparse.linalg import spsolve
from app.asset_attributes import load_paint_mesh
from app.coherent_control import ANGLES, known_cameras
from app.local_paint import recorded_paint_masks
from app.regional_projection import assess, grid
from app.texturing import rasterize_uv, SurfaceRenderer

FALLBACK = np.array([165, 107, 56])


def unsupported_prior(refs):
    """Reject broadening the gap mask if a source could contain the prior."""
    if set(refs) != set(ANGLES):
        return False
    for ref in refs.values():
        visible = ref[:, :, 3] > 200
        if (
            not visible.any()
            or (np.abs(ref[visible, :3].astype(np.int16) - FALLBACK).max(1) <= 24).any()
        ):
            return False
    return True


def soft_gaps(tex, missing, protected):
    delta = np.abs(tex.astype(np.int16) - FALLBACK).max(2)
    return missing & ~protected & (delta > 0) & (delta <= 8)


def sharp_edges(texture, faces, seen, gaps):
    """Count strong transitions within a triangle. Ignore unknowns and atlas cuts."""
    design = seams = 0
    for axis in (0, 1):
        f, s, g, t = (a.swapaxes(axis, 0) for a in (faces, seen, gaps, texture))
        valid = (f[:-1] >= 0) & (f[:-1] == f[1:])
        edge = valid & (np.abs(np.diff(t.astype(np.int16), axis=0)).max(axis=2) >= 50)
        design += int(np.count_nonzero(edge & s[:-1] & s[1:]))
        seams += int(np.count_nonzero(edge & ((s[:-1] & g[1:]) | (g[:-1] & s[1:]))))
    return dict(observed_edges=design, gap_edges=seams)


def supported(mesh, refs, positions, normals, eligible, estimate, roles=ANGLES):
    import cv2
    from scipy.ndimage import minimum_filter, maximum_filter

    # Compare proposals against flat interiors only. Depth rejects hidden faces.
    samples = positions[eligible].astype("f")
    direction = normals[eligible].astype("f")
    direction /= np.maximum(np.linalg.norm(direction, axis=1, keepdims=True), 1e-7)
    points = np.column_stack([samples, np.ones(len(samples), dtype="f")])
    cameras = known_cameras(mesh)
    rr = SurfaceRenderer(mesh)
    total = np.zeros(len(points))
    evidence = np.zeros_like(samples)
    squared = np.zeros(len(points))
    try:
        for role in roles:
            camera, matrix = cameras[role]
            depth = rr.render(matrix, 512, positions=True)
            center, span = grid(depth[:, :, 3] > 0.5)
            src, width = grid(refs[role][:, :, 3] > 127)
            ratio = span / width
            ref = cv2.warpAffine(
                refs[role],
                np.column_stack([np.eye(2) * ratio, center - src * ratio]),
                (512, 512),
            )
            # Never drag a printed edge onto an unobserved face.
            contrast = maximum_filter(ref, size=(7, 7, 1)) - minimum_filter(
                ref, size=(7, 7, 1)
            )
            stable = (contrast.max(2) < 38) & (ref[:, :, 3] > 245)
            clip = points @ matrix.T
            xy = clip[:, :2] / clip[:, 3:4]
            x, y = np.floor((xy * [1, -1] + 1) * 256).astype(int).clip(0, 511).T
            to_camera = camera["position"] - samples
            facing = (direction * to_camera).sum(1) / np.maximum(
                np.linalg.norm(to_camera, axis=1), 1e-8
            )
            good = (
                (facing > 0.25)
                & stable[y, x]
                & (depth[y, x, 3] > 0.5)
                & (
                    np.linalg.norm(depth[y, x, :3] - samples, axis=1)
                    < mesh.extents.max() * 0.012
                )
            )
            weight = facing**2 * good
            color = ref[y, x, :3].astype(float)
            evidence += weight[:, None] * color
            total += weight
            squared += weight * (color**2).mean(1)
    finally:
        rr.close()
    denom = np.maximum(total, 1e-8)
    avg = evidence / denom[:, None]
    variance = squared / denom - (avg**2).mean(1)
    old = np.abs(avg - FALLBACK).mean(1)
    new = np.abs(avg - estimate[eligible]).mean(1)
    reliable = (total > 0.14) & (variance < 18**2) & (old > 12)
    repair = estimate.copy()
    repair[eligible] = np.where(
        (new < 20)[:, None], 0.75 * estimate[eligible] + 0.25 * avg, avg
    )
    accepted = np.zeros(len(eligible), bool)
    accepted[eligible] = reliable
    return repair, accepted


def select_repair(scores):
    """Require a real color gain and the existing per-view and average paint limits."""

    def error(metrics):
        values = np.array(metrics, dtype=float, copy=True)
        if values.shape != (8, 3) or not np.isfinite(values).all():
            raise ValueError("Incomplete view measurements")
        values[:, 2] = abs(values[:, 2] - 1)
        return values

    baseline = error(scores["original"])
    winner = "original"
    best = -0.001
    for name, metrics in scores.items():
        diff = error(metrics) - baseline
        avg = diff.mean(axis=0)
        if (diff.max(axis=0) > [0.05, 0.006, 0.01]).any() or (
            avg > [0, 0.001, 0.002]
        ).any():
            continue
        if avg[0] < best:
            winner, best = name, avg[0]
    return winner


def diffuse(mesh, ids, rgb, observed):
    """Solve for unobserved faces on each connected material independently."""
    v, index = np.unique(mesh.vertices, axis=0, return_inverse=True)
    geom = trimesh.Trimesh(v, index.ravel()[mesh.faces], process=False)
    n = len(mesh.faces)
    part = np.asarray(
        mesh.vertex_attributes.get("_PART_ID", np.zeros(len(mesh.vertices)))
    ).ravel()[mesh.faces]
    if np.any(part != part[:, :1]):
        raise ValueError("Ambiguous material boundary")
    a, b = geom.face_adjacency.T
    valid = part[a, 0] == part[b, 0]
    a, b = a[valid], b[valid]
    dot = (geom.face_normals[a] * geom.face_normals[b]).sum(1).clip(-1, 1)
    centers = geom.triangles_center
    delta = np.linalg.norm(centers[a] - centers[b], axis=1)
    w = geom.extents.max() / (np.maximum(delta, 1e-8) * (1 + 8 * (1 - dot)))
    graph = coo_matrix((w, (a, b)), shape=(n, n)).tocsr()
    graph = graph + graph.T
    count = np.bincount(ids[observed], minlength=n)
    known = count > 0
    _, labels = connected_components(graph, directed=False)
    linked = np.isin(labels, labels[known])
    averages = np.zeros((n, 3))
    np.add.at(averages, ids[observed], rgb[observed])
    averages /= np.maximum(count[:, None], 1)
    unknown = linked & ~known
    if unknown.any():
        laplace = diags(np.asarray(graph.sum(axis=1)).ravel()) - graph
        averages[unknown] = spsolve(
            laplace[unknown][:, unknown], graph[unknown] @ averages
        )
    if not np.isfinite(averages).all():
        raise ValueError("Invalid diffusion")
    result = rgb.copy()
    fill = linked[ids] & ~observed
    result[fill] = averages[ids[fill]]
    return result, fill


def proposals(
    folder,
    stem,
    *,
    visibility=False,
    materials=False,
    palette=False,
    patterns=False,
    residual=False,
    transport=False,
    reserve=False,
    boundary=False,
):
    mesh = load_paint_mesh(folder / (stem + ".glb"))
    tex = np.asarray(mesh.visual.material.baseColorTexture.convert("RGB"))[::-1].copy()
    with Image.open(folder / "diagnostics" / (stem + "-conflicts.png")) as im:
        seen, missing, protected = recorded_paint_masks(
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
    rgb = tex[surface].astype(float)
    observed = (seen & ~protected)[surface]
    target = (missing & ~protected)[surface] & np.all(rgb == FALLBACK, axis=1)
    if not observed.any() or not target.any():
        return None, None
    dist, nearest = distance_transform_edt(~surface, return_indices=True)

    def texture(colors, changed, extra=None):
        image = tex.copy()
        allowed = target if extra is None else target | extra[surface]
        change = np.zeros_like(surface)
        change[surface] = changed & allowed
        image[change] = np.rint(colors[changed & allowed]).clip(0, 255).astype("uint8")
        gutter = (
            (~surface)
            & (dist <= 8)
            & change[tuple(nearest)]
            & (np.all(image == FALLBACK, axis=2) | (False if extra is None else extra))
        )
        image[gutter] = image[nearest[0, gutter], nearest[1, gutter]]
        if not np.array_equal(image[surface][~allowed], rgb[~allowed]):
            raise ValueError("Changed confirmed paint")
        return Image.fromarray(image[::-1])

    refs = {}
    for role in ANGLES:
        with Image.open(folder / "references" / (role + ".png")) as im:
            refs[role] = np.array(im.convert("RGBA").resize((512, 512)))
    base, reachable = diffuse(mesh, ids, rgb, observed)
    repair, accepted = supported(
        mesh, refs, pos[surface, :3], norm[surface, :3], target, base
    )
    anchored, more = diffuse(mesh, ids, repair, observed | accepted)
    variants = dict(
        original=Image.fromarray(tex[::-1]),
        diffuse=texture(base, reachable),
        votes=texture(repair, accepted),
        anchored=texture(anchored, more | accepted),
    )
    origin = folder / "diagnostics" / (stem + "-paint-origin.png")
    if origin.is_file() and not any(
        (visibility, materials, palette, patterns, residual, transport, reserve)
    ):
        from .reserve import recorded

        extra = recorded(origin, tex, seen, missing, protected)
        if extra.any():
            variants["tracked"] = texture(anchored, more | accepted, extra)
    if reserve:
        from .reserve import candidates

        extra, local = candidates(tex, seen, missing, protected, surface)
        variants["wide"] = texture(anchored, more | accepted, extra)
        variants["local"] = texture(anchored, more | accepted, local)
        reserve_info = dict(
            near=int(extra[surface].sum()),
            local=int(local[surface].sum()),
            exact=int(target.sum()),
            disconnected=int((extra[surface] & ~(more | accepted)).sum()),
            observed=int(
                (
                    seen & surface & (np.abs(tex.astype(int) - FALLBACK).max(2) <= 18)
                ).sum()
            ),
            margins=int((extra & ~surface).sum()),
        )
    if boundary:
        from .reserve import recorded, candidates

        extra, _ = candidates(tex, seen, missing, protected, surface)
        if origin.is_file():
            extra[surface] = recorded(origin, tex, seen, missing, protected)[surface]
        variants["surface"] = texture(anchored, more | accepted, extra & surface)
        variants["padding"] = texture(anchored, more | accepted, extra)
        if extra[surface].any():
            revised, votes = supported(
                mesh,
                refs,
                pos[surface, :3],
                norm[surface, :3],
                extra[surface],
                anchored,
            )
            revised[~votes] = anchored[~votes]
            variants["confirmed"] = texture(revised, more | accepted | votes, extra)
        else:
            variants["confirmed"] = variants["padding"]
        from .footprint import agreement

        variants["aligned"], variants["soft"] = agreement(
            mesh, refs, variants["anchored"], variants["padding"]
        )
    if transport:
        from .surface_owner import transport as carry

        extra = soft_gaps(tex, missing, protected)
        candidate, linked = carry(
            mesh, ids, pos[surface, :3], rgb, observed, target | extra[surface]
        )
        variants["transport"] = texture(candidate, linked, extra)
    if residual:
        from .residual import repair as recover_residual

        # Never change a projected pixel or a protected head/wheel sample.
        current = np.asarray(variants["anchored"])[::-1].copy()
        safe = missing & ~seen & ~protected
        fixed, changed = recover_residual(
            mesh,
            ids,
            pos[surface, :3],
            norm[surface, :3],
            current[surface],
            safe[surface],
            observed,
            FALLBACK,
        )
        mask = np.zeros_like(surface)
        mask[surface] = changed
        current[mask] = np.rint(fixed[changed]).astype("uint8")
        pad = (~surface) & safe & (dist <= 8) & mask[tuple(nearest)]
        current[pad] = current[nearest[0, pad], nearest[1, pad]]
        variants["residual"] = Image.fromarray(current[::-1])
    if patterns:
        from .patterns import patterns as sample_patterns

        values, confirmed = sample_patterns(
            mesh, folder, pos[surface, :3][target], norm[surface, :3][target]
        )
        pattern = np.zeros_like(target)
        pattern[target] = confirmed
        seeds = repair.copy()
        seeds[pattern] = values[confirmed]
        spread, linked = diffuse(mesh, ids, seeds, observed | accepted | pattern)
        variants["patterns"] = texture(spread, linked | accepted | pattern)
        direct = anchored.copy()
        direct[pattern] = values[confirmed]
        variants["direct"] = texture(direct, more | accepted | pattern)
    if visibility:
        from .visible_fill import visible_fill

        holes = np.zeros_like(surface)
        holes[surface] = target
        values, keep = visible_fill(mesh, folder, holes)
        evidence = rgb.copy()
        evidence[target] = values
        matched = np.zeros_like(target)
        matched[target] = keep
        variants["visible"] = texture(evidence, matched)
        guided, rest = diffuse(mesh, ids, evidence, observed | matched)
        variants["guided"] = texture(guided, matched | rest)
    if materials:
        from .material_fill import recover

        values, use = recover(
            mesh, folder, pos[surface, :3][target], norm[surface, :3][target]
        )
        voted = repair.copy()
        mask = np.zeros_like(target)
        mask[target] = use
        voted[mask] = values[use]
        guided, filled = diffuse(mesh, ids, voted, observed | accepted | mask)
        variants["materials"] = texture(guided, filled | accepted | mask)
    if palette:
        extra = soft_gaps(tex, missing, protected)
        if not unsupported_prior(refs):
            extra[:] = False
        variants["palette"] = texture(anchored, more | accepted, extra)
        from .material_fill import openings

        clean, removed = openings(mesh, folder, refs)
        variants["openings"] = variants["palette"]
        if sum(removed.values()):
            corrected, valid = supported(
                mesh,
                clean,
                pos[surface, :3],
                norm[surface, :3],
                target | extra[surface],
                base,
            )
            spread, joined = diffuse(mesh, ids, corrected, observed | valid)
            variants["openings"] = texture(spread, joined | valid, extra)
    scores = assess(mesh, refs, variants, {}, {})
    from .reserve import improved

    if "tracked" in variants and not boundary:
        from .footprint import recover

        recover(mesh, refs, variants, scores)
    allowed = (
        scores
        if improved(scores)
        else {k: v for k, v in scores.items() if k != "tracked"}
    )
    selected = select_repair(allowed)
    parallel_check = None
    if selected in ("filtered", "tracked"):
        from .footprint import orthographic, accepted as passed

        parallel_check = orthographic(
            mesh, folder, dict(variants, filtered=variants[selected])
        )
        if not passed(parallel_check):
            selected = select_repair(
                {k: v for k, v in allowed.items() if k != selected}
            )

    source_report = None
    if not any(
        (
            visibility,
            materials,
            palette,
            patterns,
            residual,
            transport,
            reserve,
            boundary,
        )
    ):
        from .chroma import compare_sources

        source_report = compare_sources(folder, stem, mesh, refs, variants, scores)
        if source_report and source_report["eligible"] and selected == "anchored":
            selected = "source_guard"

    face_map = np.full(surface.shape, -1, dtype=np.int32)
    face_map[surface] = ids
    holes = np.zeros_like(surface)
    holes[surface] = target
    stats = dict(
        strong_transitions=sharp_edges(tex, face_map, seen & ~protected, holes),
        selected=selected,
        near_prior=int(soft_gaps(tex, missing, protected)[surface].sum()),
        gaps=int(target.sum()),
        observed=int(observed.sum()),
        protected=int(protected.sum()),
        remaining={
            name: int(
                np.sum(
                    target & np.all(np.asarray(img)[::-1][surface] == FALLBACK, axis=1)
                )
            )
            for name, img in variants.items()
        },
        scores={name: a.tolist() for name, a in scores.items()},
    )
    if source_report is not None:
        stats["source_guard"] = source_report
    if parallel_check is not None:
        stats["filtered_orthographic"] = {
            k: v.tolist() for k, v in parallel_check.items()
        }
    if reserve:
        stats["reserve"] = reserve_info
    if patterns:
        stats["confirmed_patterns"] = int(pattern.sum())
    if palette:
        stats["openings"] = removed
        stats["extra_surface"] = int(extra[surface].sum())
        stats["extra_filled"] = int((extra[surface] & (more | accepted)).sum())
    return stats, variants
