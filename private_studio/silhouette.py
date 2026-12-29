"""Conservative static-mesh trial for excess volumes in eight-view sheets."""

import numpy as np
import cv2
import trimesh
from scipy.spatial import cKDTree
from scipy.sparse.csgraph import connected_components
from scipy.sparse import coo_matrix
from PIL import Image

from app.coherent_control import ANGLES
from app.regional_projection import grid
from app.texturing import SurfaceRenderer


def align(mesh, folder, size=320, *, transforms=None):
    views = {}
    center = mesh.bounds.mean(axis=0)
    radius = np.linalg.norm(mesh.vertices - center, axis=1).max()
    for name, angle in ANGLES.items():
        with Image.open(folder / "references" / (name + ".png")) as src:
            ref = np.asarray(src.convert("RGBA"))
        origin, width = grid(ref[:, :, 3] > 127)
        az = np.deg2rad(angle)
        el = np.arctan(0.14)
        right = np.array([np.cos(az), 0, -np.sin(az)])
        eye = np.array([np.cos(el) * np.sin(az), np.sin(el), np.cos(el) * np.cos(az)])
        basis = np.stack([right, np.cross(eye, right), -eye]) * (0.92 / radius)
        matrix = np.eye(4)
        matrix[:3, :3] = basis
        matrix[:3, 3] = -basis @ center
        xy = (mesh.vertices - center) @ basis[:2].T * [size / 2, -size / 2] + (
            size - 1
        ) / 2
        span = np.ptp(xy, axis=0).max()
        anchor = (xy.min(0) + xy.max(0)) / 2
        scale = span / width
        if transforms is not None:
            transforms[name] = (scale, anchor - scale * origin)
        projected = cv2.warpAffine(
            ref,
            np.column_stack((np.eye(2) * scale, anchor - scale * origin)),
            (size, size),
        )
        views[name] = (matrix, projected)
    return views


def geometry(mesh):
    verts, index = np.unique(mesh.vertices, axis=0, return_inverse=True)
    return trimesh.Trimesh(verts, index.ravel()[mesh.faces], process=False)


def suspect(mesh, views):
    # Two opposing profiles must see background. Require a diagonal witness too.
    votes = {}
    for name, (matrix, ref) in views.items():
        size = len(ref)
        coords = mesh.vertices @ matrix[:2, :3].T + matrix[:2, 3]
        xy = (
            np.rint(coords * [size / 2, -size / 2] + (size - 1) / 2)
            .astype(int)
            .clip(0, size - 1)
        )
        dist = cv2.distanceTransform(
            (ref[:, :, 3] < 80).astype("uint8"), cv2.DIST_L2, 5
        )
        votes[name] = dist[xy[:, 1], xy[:, 0]] > size * 0.015
    opposite = (votes["left"] & votes["right"]) | (votes["front"] & votes["back"])
    diagonal = np.any([votes[k] for k in ANGLES if "_" in k], axis=0)
    flag = opposite & diagonal
    if not flag.any():
        return None
    edges = mesh.edges_unique
    links = edges[flag[edges].all(1)]
    n = len(flag)
    graph = coo_matrix((np.ones(len(links)), links.T), shape=(n, n))
    _, labels = connected_components(graph, directed=False)
    faces = mesh.faces[flag[mesh.faces].all(1)]
    if not len(faces):
        return None
    area = mesh.area_faces[flag[mesh.faces].all(1)]
    weights = np.bincount(labels[faces[:, 0]], weights=area)
    fraction = weights.max() / mesh.area
    selected = mesh.vertices[(labels == weights.argmax()) & flag]
    return dict(
        area=float(fraction),
        low=selected.min(0).tolist(),
        high=selected.max(0).tolist(),
    )


def metrics(mesh, views):
    renderer = SurfaceRenderer(mesh)
    result = {}
    try:
        for name, (matrix, ref) in views.items():
            img = renderer.render(matrix, len(ref))
            observed = ref[:, :, 3] > 127
            actual = img[:, :, 3] > 0.5
            common = actual & observed
            union = (actual | observed).sum()
            distance = np.abs(img[:, :, :3] * 255 - ref[:, :, :3]).mean(axis=2)
            result[name] = dict(
                iou=float(common.sum() / union),
                recall=float(common.sum() / observed.sum()),
                color=float(distance[common].mean()) if common.any() else 255.0,
            )
    finally:
        renderer.close()
    return result


def propose(mesh, region, offset):
    lo, hi = np.asarray(region["low"]), np.asarray(region["high"])
    span = (hi - lo) / mesh.extents
    axis = int(np.argmin(span))
    if axis == 1 or span[axis] > 0.38 or span[1] < 0.12:
        return None
    scale = mesh.extents.max()
    lower, upper = mesh.bounds.copy()
    lower -= scale * 0.1
    upper += scale * 0.1
    mid = mesh.bounds.mean(0)
    if lo[axis] > mid[axis]:
        lower[axis] = (mid[axis] + lo[axis]) / 2
    elif hi[axis] < mid[axis]:
        upper[axis] = (mid[axis] + hi[axis]) / 2
    else:
        return None
    if hi[1] > mesh.bounds[1, 1] - 0.05 * scale:
        lower[1] = lo[1] - offset * scale
    elif lo[1] < mesh.bounds[0, 1] + 0.05 * scale:
        upper[1] = hi[1] + offset * scale
    else:
        return None
    cutter = trimesh.creation.box(bounds=np.array([lower, upper]))
    cut = trimesh.boolean.difference([mesh, cutter], engine="manifold")
    if (
        not cut.is_volume
        or cut.body_count != mesh.body_count
        or cut.volume < 0.52 * mesh.volume
    ):
        return None
    return cut


def atlas_mask(surface, margin, selected):
    """Map surface samples into the exported atlas, including padding and UV flip."""
    mask = np.zeros(surface.shape, bool)
    mask[surface] = selected
    return mask[tuple(margin)][::-1]


def bake(
    mesh,
    folder,
    resolution=1024,
    *,
    front_priority=False,
    registered=None,
    completion=None,
    evidence=None,
    combine=None,
):
    from app.texturing import rasterize_uv
    from scipy.ndimage import distance_transform_edt
    import xatlas

    if mesh.visual.kind == "texture":
        mapping, indices, uv = np.arange(len(mesh.vertices)), mesh.faces, mesh.visual.uv
    else:
        atlas = xatlas.Atlas()
        atlas.add_mesh(mesh.vertices.astype("f"), mesh.faces.astype("uint32"))
        pack = xatlas.PackOptions()
        pack.resolution = resolution
        pack.padding = 4
        atlas.generate(pack_options=pack)
        if atlas.atlas_count != 1:
            raise ValueError("Multiple atlases")
        mapping, indices, uv = atlas[0]
    pos, norm = rasterize_uv(mesh, indices, uv, mapping, resolution)
    surface = pos[:, :, 3] > 0.5
    xyz = pos[surface, :3]
    normals = norm[surface, :3]
    normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-8)
    weight = np.zeros(len(xyz))
    observations = []
    uniform = np.zeros(len(xyz), bool) if completion is not None else None
    rgb = np.zeros_like(xyz, dtype=np.uint8)
    renderer = SurfaceRenderer(mesh, clay=True)
    try:
        for role, (matrix, ref) in (registered or align(mesh, folder, 512)).items():
            depth = renderer.render(matrix, len(ref), positions=True)
            pts = xyz @ matrix[:2, :3].T + matrix[:2, 3]
            x, y = (
                np.floor((pts * [1, -1] + 1) * len(ref) * 0.5)
                .astype(int)
                .clip(0, len(ref) - 1)
                .T
            )
            facing = normals @ (-matrix[2, :3] / np.linalg.norm(matrix[2, :3]))
            gap = np.linalg.norm(depth[y, x, :3] - xyz, axis=1) / mesh.extents.max()
            valid = (
                (facing > 0.14)
                & (depth[y, x, 3] > 0.5)
                & (gap < 0.009)
                & (ref[y, x, 3] > 245)
            )
            confidence = facing - 8 * gap
            if front_priority and role == "front":
                confidence += np.where(facing > 0.32, 1.0, 0.0)
            if combine is not None:
                observations.append(
                    (ref[y, x, :3], np.where(valid, confidence, 0).astype("f"))
                )
            take = valid & (confidence > weight)
            if uniform is not None:
                kernel = np.ones((7, 7), np.uint8)
                stable = (cv2.dilate(ref, kernel) - cv2.erode(ref, kernel)).max(2) < 38
                uniform[take] = stable[y[take], x[take]]
            rgb[take] = ref[y[take], x[take], :3]
            weight[take] = confidence[take]
    finally:
        renderer.close()
    seen = weight > 0
    if not seen.any():
        raise ValueError("No visible evidence")
    if combine is not None:
        rgb = combine(observations)
    if completion is None:
        tree = cKDTree(xyz[seen])
        rgb[~seen] = rgb[seen][tree.query(xyz[~seen], workers=3)[1]]
    else:
        rgb = completion(xyz, normals, rgb, weight, uniform, mesh.extents.max())
    image = np.zeros((resolution, resolution, 3), dtype=np.uint8)
    image[surface] = rgb
    margin = distance_transform_edt(
        ~surface, return_distances=False, return_indices=True
    )
    if evidence is not None:
        evidence.update(surface=surface, margin=tuple(margin))
    image = image[tuple(margin)]
    mat = trimesh.visual.material.PBRMaterial(
        baseColorTexture=Image.fromarray(image[::-1]),
        metallicFactor=0,
        roughnessFactor=1,
    )
    return trimesh.Trimesh(
        vertices=mesh.vertices[mapping],
        faces=indices,
        visual=trimesh.visual.TextureVisuals(uv=uv, material=mat),
        process=False,
    ), float(seen.mean())


def investigate(mesh, folder):
    base = align(mesh, folder)
    main = geometry(mesh)
    region = suspect(main, base)
    before = metrics(mesh, base)
    best = None
    if region and region["area"] > 0.05 and main.is_volume:
        for offset in (0, 0.02, 0.04, 0.055):
            proposal = propose(main, region, offset)
            if proposal is None:
                continue
            score = metrics(proposal, align(proposal, folder))
            improvement = np.array([score[k]["iou"] - before[k]["iou"] for k in ANGLES])
            if (
                improvement.mean() > 0.03
                and improvement.min() >= -0.002
                and (not best or improvement.mean() > best[0])
            ):
                best = float(improvement.mean()), proposal, offset
    return (best[1] if best else mesh), dict(
        region=region, offset=best[2] if best else None, before=before
    )
