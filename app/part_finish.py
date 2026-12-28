"""Transfer exterior UVs and recover hidden cut surfaces per component."""

import cv2
import numpy as np
import trimesh
from scipy.spatial import cKDTree
from PIL import Image
from .regional_projection import grid


def segment(image, labels, foreground):
    # Align the reference once per view. Interior seeds compete for ambiguous edges.
    center, span = grid(foreground)
    origin, width = grid(image[:, :, 3] > 127)
    matrix = np.column_stack((np.eye(2) * span / width, center - origin * span / width))
    ref = cv2.warpAffine(image, matrix, foreground.shape[::-1])
    valid = (ref[:, :, 3] > 160) & foreground
    colors = ref[:, :, :3].astype("f")
    best = np.full(valid.shape, np.inf)
    result = np.zeros_like(labels)
    for index in np.unique(labels[valid]):
        if not index:
            continue
        region = valid & (labels == index)
        depth = cv2.distanceTransform(region.astype("uint8"), cv2.DIST_L2, 5)
        seeds = depth >= min(3, depth.max())
        median = np.median(colors[seeds], axis=0)
        distance = cv2.distanceTransform((~region).astype("uint8"), cv2.DIST_L2, 5)
        cost = distance - depth + np.linalg.norm(colors - median, axis=2) / 48
        take = valid & (distance <= 3) & (cost < best)
        result[take] = index
        best[take] = cost[take]
    return result, ref


def transfer(source, part, tree):
    # Find the original triangle at each new face center, then interpolate
    # all corners on that same chart so a UV seam cannot span the atlas.
    points = part.triangles_center
    ids = tree.query(points, k=min(24, len(source.faces)))[1].reshape(len(points), -1)
    tri = source.triangles[ids].reshape(-1, 3, 3)
    repeated = np.repeat(points, ids.shape[1], axis=0)
    closest = trimesh.triangles.closest_point(tri, repeated)
    dist = np.linalg.norm(closest - repeated, axis=1).reshape(ids.shape)
    selected = ids[np.arange(len(points)), dist.argmin(1)]
    outside = dist.min(1) < source.extents.max() * 1e-5
    coords = trimesh.triangles.points_to_barycentric(
        np.repeat(source.triangles[selected], 3, axis=0), part.triangles.reshape(-1, 3)
    ).reshape(-1, 3, 3)
    coords = np.clip(np.nan_to_num(coords), 0, 1)
    coords /= np.maximum(coords.sum(2, keepdims=True), 1e-12)
    uv = coords @ source.visual.uv[source.faces[selected]]
    return outside, uv


def finish(source, part, tree):
    outside, uv = transfer(source, part, tree)
    if not outside.any() or outside.all():
        raise ValueError("Missing exterior or interface")
    # Smooth only buried vertices, preserving the rim and the original exterior.
    verts = part.vertices.copy()
    fixed = np.zeros(len(verts), bool)
    fixed[part.faces[outside]] = True
    trial = verts.copy()
    free = ~fixed
    edges = part.edges
    average = np.zeros_like(verts)
    np.add.at(average, edges[:, 0], verts[edges[:, 1]])
    average /= np.bincount(edges[:, 0], minlength=len(verts)).clip(1)[:, None]
    trial[free] += 0.12 * (average[free] - verts[free])
    # Use only samples from the same component for the hidden palette.
    pixels = np.asarray(source.visual.material.baseColorTexture.convert("RGB"))[::-1]
    h, w = pixels.shape[:2]
    samples = uv[outside].mean(1)
    xy = (samples * [w, h]).astype(int).clip([0, 0], [w - 1, h - 1])
    colors = pixels[xy[:, 1], xy[:, 0]]
    inside = part.triangles_center[~outside]
    ids = (
        cKDTree(part.triangles_center[outside])
        .query(inside, k=min(7, len(colors)))[1]
        .reshape(len(inside), -1)
    )
    shade = np.median(colors[ids], axis=1).astype("uint8")
    # Each buried triangle gets a padded swatch below the original image.
    cols = w // 4
    rows = (len(inside) + cols - 1) // cols
    strip = np.zeros((rows * cols, 3), dtype="uint8")
    strip[: len(shade)] = shade
    strip = strip.reshape(rows, cols, 3).repeat(4, 0).repeat(4, 1)
    atlas = np.concatenate((pixels, pixels[:1], strip, pixels[-1:]))
    uv[:, :, 1] *= h / len(atlas)
    i = np.arange(len(inside))
    uv[~outside] = np.column_stack(
        ((i % cols * 4 + 2) / w, (h + 3 + i // cols * 4) / len(atlas))
    )[:, None, :]
    material = trimesh.visual.material.PBRMaterial(
        baseColorTexture=Image.fromarray(atlas[::-1]),
        metallicFactor=0,
        roughnessFactor=1,
    )
    faces = part.faces.ravel()
    obj = trimesh.Trimesh(
        trial[faces],
        np.arange(len(faces)).reshape(-1, 3),
        process=False,
        visual=trimesh.visual.TextureVisuals(uv=uv.reshape(-1, 2), material=material),
    )
    pivot = part.triangles_center[~outside].mean(0)
    return (
        obj,
        pivot,
        dict(hidden=len(inside), smoothed=int((trial != verts).any(1).sum())),
    )


def synchronize(parts, painted, info):
    """Use one displacement on either side, pinning exterior and degenerate faces."""
    old = np.vstack([p.triangles.reshape(-1, 3) for p in parts.values()])
    new = np.vstack([p.vertices for p in painted.values()])
    _, inv = np.unique(old, axis=0, return_inverse=True)
    inv = inv.ravel()
    change = np.zeros((inv.max() + 1, 3))
    np.add.at(change, inv, new - old)
    change /= np.bincount(inv)[:, None]
    change[inv[(new == old).all(1)]] = 0

    def normals(points):
        a, b, c = points.reshape(-1, 3, 3).transpose(1, 0, 2)
        return np.cross(b - a, c - a)

    orig = normals(old)
    for _ in range(10):
        new = (old + change[inv]).astype("f4").astype(float)
        ratio = (orig * normals(new)).sum(1) / np.maximum((orig**2).sum(1), 1e-30)
        bad = (ratio < 0.8) | (ratio > 1.2)
        if not bad.any():
            break
        change[inv.reshape(-1, 3)[bad]] = 0
    else:
        new = old
    pos = 0
    for name, obj in painted.items():
        section = slice(pos, pos + len(obj.vertices))
        obj.vertices = new[section].copy()
        info[name]["smoothed"] = len(
            np.unique(inv[section][(old[section] != new[section]).any(1)])
        )
        pos += len(obj.vertices)


def unify(parts, height):
    """Pack separate hidden palettes once, keeping the exterior texture shared."""
    layers = []
    for obj in parts.values():
        pixels = np.array(obj.visual.material.baseColorTexture)[::-1]
        if not layers:
            layers.append(pixels[: height + 1])
        y = obj.visual.uv[:, 1] * len(pixels)
        y[y > height + 0.5] += sum(map(len, layers[1:]))
        obj.visual.uv[:, 1] = y
        layers.append(pixels[height + 1 : -1])
    atlas = np.concatenate([*layers, layers[0][-2:-1]])
    material = trimesh.visual.material.PBRMaterial(
        baseColorTexture=Image.fromarray(atlas[::-1]),
        metallicFactor=0,
        roughnessFactor=1,
    )
    for obj in parts.values():
        obj.visual.uv[:, 1] /= len(atlas)
        obj.visual.material = material


def joined(parts):
    items = list(parts.values())
    combined = trimesh.util.concatenate(
        [trimesh.Trimesh(o.vertices, o.faces, process=False) for o in items]
    )
    combined.visual = trimesh.visual.TextureVisuals(
        uv=np.vstack([o.visual.uv for o in items]), material=items[0].visual.material
    )
    return combined


def relief(mask, reference, positions, radius=0.64):
    """Separate horizontal strokes from dark outlines crossing the cheek."""
    use = mask & (reference[:, :, :3].mean(2) < 98) & (positions[:, :, 3] > 0.5)
    use = cv2.morphologyEx(
        use.astype("uint8"), cv2.MORPH_OPEN, np.ones((1, 7), np.uint8)
    )
    count, labels, stats, _ = cv2.connectedComponentsWithStats(use.astype("uint8"))
    pieces = []
    for i in range(1, count):
        x, y, w, h, area = stats[i]
        if w < 7 or w < 1.4 * h or area < 10:
            continue
        path = []
        for col in range(x, x + w):
            rows = np.where(labels[:, col] == i)[0]
            if len(rows):
                path.append(positions[rows[len(rows) // 2], col, :3])
        path = np.array(path)
        spacing = np.linalg.norm(np.diff(path, axis=0), axis=1)
        pitch = np.median(spacing)
        if pitch <= 0:
            continue
        for a, b in zip(path, path[1:]):
            if not 0.1 * pitch < np.linalg.norm(b - a) < 2.5 * pitch:
                continue
            pieces.append(
                trimesh.creation.cylinder(
                    radius=radius * pitch, segment=[a, b], sections=8
                )
            )
    return trimesh.util.concatenate(pieces) if pieces else None


def regional_color(atlas, observations, height):
    """Accumulate bounded RGB corrections only on unambiguous exterior texels."""
    pixels = np.array(atlas)[::-1].copy()
    h, w = pixels.shape[:2]
    total = np.zeros((h * w, 3), "f")
    count = np.zeros(h * w, "f")
    low = np.full(h * w, 255, np.uint8)
    high = np.zeros(h * w, np.uint8)
    for uv, labels, delta in observations:
        xy = (uv * [w, h]).astype(int)
        x, y = xy.T
        ok = (x >= 0) & (x < w) & (y >= 0) & (y < height)
        index = y[ok] * w + x[ok]
        np.minimum.at(low, index, labels[ok])
        np.maximum.at(high, index, labels[ok])
        np.add.at(total, index, np.clip(delta[ok], -15, 15))
        np.add.at(count, index, 1)
    change = total / np.maximum(count[:, None], 1)
    change[(low != high) | (low == 0)] = 0
    result = pixels.reshape(-1, 3).astype("f") + 0.27 * change
    return Image.fromarray(
        np.rint(result.clip(0, 255)).astype("uint8").reshape(pixels.shape)[::-1]
    )
