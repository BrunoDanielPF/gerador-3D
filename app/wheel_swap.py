"""Swap a supported three-wheel layout without changing the source atlas."""

import manifold3d as md
import numpy as np
import trimesh


def layout(wheels):
    if len(wheels) != 3 or not all(w.is_volume for w in wheels):
        raise ValueError("Three closed wheels required")
    order = sorted(wheels, key=lambda w: w.bounds.mean(0)[2], reverse=True)
    front = order[0]
    left, right = sorted(order[1:], key=lambda w: w.centroid[0])
    c = np.array([w.bounds.mean(0) for w in (front, left, right)])
    r = np.array([w.extents[1] / 2 for w in (front, left, right)])
    if (
        abs(c[1, 2] - c[2, 2]) > min(r[1:]) * 0.6
        or c[0, 2] - max(c[1:, 2]) < 2 * r.max()
        or c[2, 0] - c[1, 0] < r.max() * 2
        or abs(c[0, 0] - c[1:, 0].mean()) > r[0]
        or max(r[1:]) / min(r[1:]) > 1.3
        or any(abs(w.extents[1] / w.extents[2] - 1) > 0.12 for w in wheels)
    ):
        raise ValueError("Ambiguous wheel axes")
    return [front, left, right]


def textured_solid(mesh):
    pts = np.asarray(mesh.vertices)
    _, first, rev = np.unique(pts, axis=0, return_index=True, return_inverse=True)
    shared = first[rev.ravel()]
    dup = np.flatnonzero(shared != np.arange(len(pts)))
    raw = md.Mesh64(
        np.column_stack((pts, mesh.visual.uv)),
        mesh.faces.astype("uint64"),
        dup.astype("uint64"),
        shared[dup].astype("uint64"),
    )
    result = md.Manifold(raw)
    if result.status() != md.Error.NoError or result.is_empty():
        raise ValueError("Open source shell")
    return result


def box(lo, hi):
    return md.Manifold.cube(tuple(hi - lo)).translate(tuple(lo))


def trim(body, source, front, rear, heights):
    """Replace lower wheel zones. CSG creates cap faces with separate UVs."""
    lo, hi = body.bounds + np.array([[-1], [1]]) * max(body.extents) * 0.15
    mid = (front[2] + rear[2]) * 0.5
    front_cut = box(np.array([lo[0], lo[1], mid]), np.array([hi[0], heights[0], hi[2]]))
    rear_cut = box(lo, np.array([hi[0], heights[1], mid]))
    remaining = source - (front_cut + rear_cut)
    raw = remaining.to_mesh64()
    points = raw.vert_properties
    uv = points[:, 3:5].copy()
    # The cutter has no UV channels. Bind its caps to a dark chassis swatch.
    img = np.asarray(body.visual.material.baseColorTexture)[:, :, :3]
    y, x = np.unravel_index(
        np.argmin(np.abs(img.astype("i2") - [41, 57, 70]).sum(2)), img.shape[:2]
    )
    cap = (uv == 0).all(1)
    uv[cap] = [(x + 0.5) / img.shape[1], 1 - (y + 0.5) / img.shape[0]]
    result = trimesh.Trimesh(points[:, :3], raw.tri_verts, process=False)
    result.visual = trimesh.visual.TextureVisuals(uv=uv, material=body.visual.material)
    return result


def wheel(radius, width, palette, bore):
    rings = np.linspace(bore / radius, 0.86, 30)
    profile = np.vstack(
        [
            np.column_stack([rings, -np.ones_like(rings)]),
            [[0.94, -0.9], [1, -0.65], [1, 0.65], [0.94, 0.9]],
            np.column_stack([rings[::-1], np.ones_like(rings)]),
            [rings[0], -1],
        ]
    )
    part = trimesh.creation.revolve(profile, sections=48)
    part.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [0, 1, 0]))
    dist = np.linalg.norm(part.vertices[:, 1:], axis=1)
    part.visual.vertex_colors = palette[np.rint(dist * (len(palette) - 1)).astype(int)]
    part.vertices *= np.array([width / 2, radius, radius])
    return part


def radial_colors(masks, refs):
    # The silhouette side views keep the fork from rotating with the hub.
    samples = []
    for role in ("left", "right"):
        for mask in masks.get(role, []):
            y, x = np.nonzero(mask)
            if min(np.ptp(x), np.ptp(y)) < 8:
                continue
            radius = np.hypot(
                (x - x.min()) / np.ptp(x) * 2 - 1, (y - y.min()) / np.ptp(y) * 2 - 1
            )
            samples.append(np.column_stack([radius, refs[role][y, x, :3]]))
    if not samples:
        raise ValueError("Missing side masks")
    a = np.vstack(samples)
    return np.uint8(
        [
            np.median(
                a[np.argsort(np.abs(a[:, 0] - r))[: max(1, len(a) // 40)], 1:], axis=0
            )
            for r in np.linspace(0, 1, 32)
        ]
    )


def beam(p, q, r, color):
    part = trimesh.creation.cylinder(radius=r, segment=[p, q], sections=16)
    part.visual.vertex_colors = color
    return part


def assembly(params, heights, gap, palette):
    from .axle_fit import geometry, corners

    tires, rails = geometry(params, heights, gap)
    moving = [
        wheel(r, w, palette, 0.013 * gap).apply_translation(center)
        for center, r, w in tires
    ]
    steel = [57, 72, 84, 255]
    fixed = []
    from .volume_parts import solid, surface

    swept = [
        md.Manifold.cylinder(
            w + gap * 0.001, r * 1.002, circular_segments=96, center=True
        )
        .rotate([0, 90, 0])
        .translate(tuple(center))
        for center, r, w in tires
    ]
    for rail in rails:
        obj = trimesh.convex.convex_hull(corners(rail))
        for cutter in swept:
            obj = surface(solid(obj) - cutter)
        if obj.is_empty:
            continue
        obj.visual.vertex_colors = steel
        fixed.append(obj)
    for center, r, w in tires:
        delta = np.array([w * 0.5 + gap * 0.01, 0, 0])
        fixed.append(beam(center - delta, center + delta, 0.012 * gap, steel))
    return moving, fixed


def bridge(source, gap):
    from scipy.spatial import cKDTree
    from .volume_parts import surface

    chunks = sorted(
        [surface(obj) for obj in source.decompose()], key=lambda m: -m.volume
    )
    if len(chunks) == 1:
        return []
    if len(chunks) != 2:
        raise ValueError("Unexpected loose components")
    a, b = chunks
    d, i = cKDTree(a.vertices).query(b.vertices)
    if d.min() > gap * 0.04:
        raise ValueError("No nearby handlebar contact")
    start = a.vertices[i[d.argmin()]]
    end = b.vertices[d.argmin()]
    return [
        beam(
            start - 0.6 * (end - start),
            end + 0.6 * (end - start),
            gap * 0.014,
            [57, 72, 84, 255],
        )
    ]
