"""Trim stationary wheel remnants only below the confirmed chassis floor."""

import numpy as np
import manifold3d as mf
import pygltflib as gl
from PIL import Image
from .tire import array, NAMES


def measure(mask):
    y, x = np.nonzero(mask)
    if not len(x) or np.ptp(x) < 64:
        raise ValueError("Empty side")
    width = np.ptp(x)
    center = (x.max() + x.min()) / 2
    bottom = len(mask) - 1 - mask[::-1].argmax(0)
    cols = np.abs(np.arange(mask.shape[1]) - center) < 0.035 * width
    if not mask[:, cols].any(0).all():
        raise ValueError("No central support")
    return float((y.max() - np.percentile(bottom[cols], 90)) / width)


def plane(folder, params, vertices):
    track, front, back, y, r, width = params
    length = np.ptp(vertices[:, 2])
    if not 0 < r < 0.2 * length or front - back < 3 * r or abs(y - r) > 0.1 * r:
        raise ValueError("Unexpected axles")
    heights = []
    for side in ["left", "right"]:
        with Image.open(folder / "references" / (side + ".png")) as im:
            heights.append(
                measure(np.asarray(im.convert("RGBA"))[:, :, 3] > 180) * length
            )
    center = vertices[np.abs(vertices[:, 2] - (front + back) * 0.5) < 0.05 * length]
    if len(center) < 6 or np.ptp(heights) > 0.15 * r:
        raise ValueError("Unconfirmed clearance")
    height = min(*heights, float(center[:, 1].min()), 0.78 * r) * 0.92
    if height < 0.2 * r:
        raise ValueError("Low chassis")
    return height


def cut(vertices, faces, height, params, swatch):
    track, front, back, y, r, width = params
    xyz = vertices[:, :3]
    low = xyz[:, 1] < height
    outside = (abs(xyz[:, 0]) < 0.22 * track) | (
        np.minimum(abs(xyz[:, 2] - front), abs(xyz[:, 2] - back)) > 1.55 * r
    )
    if not low.any() or np.any(low & outside):
        raise ValueError("Unrelated underbody geometry")
    raw = mf.Mesh(np.asarray(vertices, dtype="f"), np.asarray(faces, dtype="I"))
    raw.merge()
    solid = mf.Manifold(raw).as_original()
    if solid.status() != mf.Error.NoError or solid.volume() <= 0:
        raise ValueError("Invalid body")
    clipped = solid.trim_by_plane([0, 1, 0], height)
    loss = 1 - clipped.volume() / solid.volume()
    before = solid.decompose()
    after = clipped.decompose()
    # Tiny disconnected flakes wholly below the plane may disappear, never split the chassis.
    remaining = [piece for piece in before if piece.bounding_box()[4] > height]
    if (
        any(
            piece.volume() > 1e-5 * solid.volume() and piece.bounding_box()[4] <= height
            for piece in before
        )
        or clipped.status() != mf.Error.NoError
        or not 0 < loss < 0.035
        or len(after) != len(remaining)
    ):
        raise ValueError("Unsafe cut")
    data = clipped.to_mesh()
    points = data.vert_properties.copy()
    triangles = data.tri_verts.copy()
    cap = np.zeros(len(triangles), bool)
    for i, run in enumerate(data.run_original_id):
        if run != solid.original_id():
            cap[data.run_index[i] // 3 : data.run_index[i + 1] // 3] = True
    ids, remap = np.unique(triangles[cap], return_inverse=True)
    if not len(ids) or abs(points[ids, 1] - height).max() > 1e-5:
        raise ValueError("Invalid cap")
    triangles[cap] = len(points) + remap.reshape(-1, 3)
    extra = points[ids].copy()
    extra[:, 3:5] = swatch
    extra[:, 5:] = 0
    extra[:, 9] = 1
    points = np.vstack([points, extra])
    used, index = np.unique(triangles, return_inverse=True)
    points = points[used]
    if (
        not np.isfinite(points).all()
        or not np.allclose(points[:, 9:].sum(1), 1)
        or not np.allclose(points[:, 5:9], np.rint(points[:, 5:9]))
    ):
        raise ValueError("Joint drift")
    return (
        points,
        index.reshape(-1, 3),
        dict(
            removed_volume=float(loss),
            cap_faces=int(cap.sum()),
            floor=float(height),
            previous=float(xyz[:, 1].min()),
        ),
    )


def shade(points, faces, height, params, swatch):
    track, front, back, y, r, width = params
    x, h, z = points[:, :3].T
    region = (
        (h <= height)
        & (abs(x) > 0.22 * track)
        & (np.minimum(abs(z - front), abs(z - back)) < 1.55 * r)
    )
    # Keep faces crossing the ground-clearance limit attached to their original paint.
    selected = region[faces].all(1)
    ids, remap = np.unique(faces[selected], return_inverse=True)
    if not len(ids):
        raise ValueError("No stationary patches")
    new = faces.copy()
    new[selected] = len(points) + remap.reshape(-1, 3)
    extra = points[ids].copy()
    extra[:, 3:5] = swatch
    return (
        np.vstack([points, extra]),
        new,
        dict(shaded=int(selected.sum()), floor=float(height)),
    )


def trim(source, target, folder, params, swatch, height=None, *, paint_only=False):
    def edit(xyz, faces, doc, nodes, raw):
        limit = plane(folder, params, xyz)
        selected = limit if height is None else height
        if selected > limit + 1e-6:
            raise ValueError("Floor too high")
        operation = shade if paint_only else cut
        return operation(xyz, faces, selected, params, swatch)

    return edit_body(source, target, edit)


def edit_body(source, target, edit):
    if source.resolve() == target.resolve():
        raise ValueError("Use a copy")
    doc = gl.GLTF2.load(str(source))
    nodes = {n.name: n for n in doc.nodes}
    if not NAMES <= nodes.keys():
        raise ValueError("Missing wheels")
    body = nodes["Body"]
    if sum(n.mesh == body.mesh for n in doc.nodes) != 1:
        raise ValueError("Shared mesh")
    (prim,) = doc.meshes[body.mesh].primitives
    a = prim.attributes
    if prim.targets or any(
        v is not None and k not in {"POSITION", "TEXCOORD_0", "JOINTS_0", "WEIGHTS_0"}
        for k, v in vars(a).items()
    ):
        raise ValueError("Unsupported attributes")
    raw = bytearray(doc.binary_blob())
    layout = [
        (a.POSITION, "<f4", 3),
        (a.TEXCOORD_0, "<f4", 2),
        (a.JOINTS_0, "<u2", 4),
        (a.WEIGHTS_0, "<f4", 4),
    ]
    xyz = np.column_stack([array(doc, raw, *spec) for spec in layout])
    if doc.accessors[prim.indices].componentType != gl.UNSIGNED_INT:
        raise ValueError("Expected 32-bit indices")
    faces = array(doc, raw, prim.indices, "<u4", 1).reshape(-1, 3).copy()
    pts, f, report = edit(xyz, faces, doc, nodes, raw)

    def add(data, dtype, kind):
        value = np.asarray(data, dtype=dtype)
        raw.extend(bytes(-len(raw) % 4))
        doc.bufferViews.append(
            gl.BufferView(buffer=0, byteOffset=len(raw), byteLength=value.nbytes)
        )
        raw.extend(value.tobytes())
        acc = gl.Accessor(
            bufferView=len(doc.bufferViews) - 1,
            count=len(value),
            componentType={
                "<f4": gl.FLOAT,
                "<u2": gl.UNSIGNED_SHORT,
                "<u4": gl.UNSIGNED_INT,
            }[dtype],
            type=kind,
        )
        if kind == "VEC3":
            acc.min = value.min(0).tolist()
            acc.max = value.max(0).tolist()
        doc.accessors.append(acc)
        return len(doc.accessors) - 1

    a.POSITION = add(pts[:, :3], "<f4", "VEC3")
    a.TEXCOORD_0 = add(pts[:, 3:5], "<f4", "VEC2")
    a.JOINTS_0 = add(pts[:, 5:9], "<u2", "VEC4")
    a.WEIGHTS_0 = add(pts[:, 9:], "<f4", "VEC4")
    prim.indices = add(f.ravel(), "<u4", "SCALAR")
    doc.buffers[0].byteLength = len(raw)
    doc.set_binary_blob(bytes(raw))
    doc.save_binary(str(target))
    return report
