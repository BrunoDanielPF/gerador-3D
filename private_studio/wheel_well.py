"""Subtract the full rotating envelope with an optional lower arch relief."""

import manifold3d as mf
import numpy as np
from .clearance import edit_body
from .tire import NAMES, array


def envelope(points, pivot, *, open_base):
    sign = np.sign(pivot[0])
    lo, hi = np.min(points[:, 0] * sign), np.max(points[:, 0] * sign)
    r = np.linalg.norm(points[:, 1:] - pivot[1:], axis=1).max()
    if not (lo > r * 0.5 and hi > lo and r > 0 and 0.8 * r < pivot[1] < 1.2 * r):
        raise ValueError("Invalid wheel extent")
    # Circumscribe the swept circle rather than inscribing a polygon in it.
    radius = r * 1.015 / np.cos(np.pi / 96)
    start = lo - 0.025 * r
    length = hi - start + 0.4 * r
    cylinder = mf.Manifold.cylinder(length, radius, -1, 96, True).rotate([0, 90, 0])
    if open_base:
        bottom = mf.Manifold.cube([length, 1.4 * r, 2 * radius], True).translate(
            [0, -0.7 * r, 0]
        )
        cylinder = cylinder + bottom
    return cylinder.translate([sign * (start + length / 2), *pivot[1:]])


def carve(data, faces, cutters, swatch):
    if not np.all(data[:, 5:9] == 0) or not np.allclose(data[:, 9:], [1, 0, 0, 0]):
        raise ValueError("Body must be rigid")
    raw = mf.Mesh(
        np.asarray(data[:, :5], dtype="f", order="C"),
        np.asarray(faces, dtype="I", order="C"),
    )
    raw.merge()
    body = mf.Manifold(raw).as_original()
    if body.status() != mf.Error.NoError or body.volume() <= 0:
        raise ValueError("Invalid original body")
    tool = mf.Manifold.batch_boolean(cutters, mf.OpType.Add)
    result = body - tool
    if result.status() != mf.Error.NoError or result.is_empty():
        raise ValueError("Invalid cavity")
    loss = 1 - result.volume() / body.volume()
    pieces = body.decompose()
    gone = 0
    if len(pieces) > 1:
        for piece in pieces:
            remaining = piece - tool
            if remaining.status() != mf.Error.NoError or len(remaining.decompose()) > 1:
                raise ValueError("Split component")
            if remaining.is_empty():
                if abs(piece.volume()) > 1e-5 * body.volume():
                    raise ValueError("Significant part removed")
                gone += 1
    if loss < 0 or loss > 0.035 or len(result.decompose()) != len(pieces) - gone:
        raise ValueError("Cavity changed connectivity or volume")
    overlap = (result ^ tool).volume()
    if abs(overlap) > 1e-8 * body.volume():
        raise ValueError("Residual overlap")
    output = result.to_mesh()
    props = output.vert_properties
    tri = output.tri_verts.copy()
    interior = np.zeros(len(tri), bool)
    for i, run in enumerate(output.run_original_id):
        if run != body.original_id():
            interior[output.run_index[i] // 3 : output.run_index[i + 1] // 3] = True
    ids, index = np.unique(tri[interior], return_inverse=True)
    tri[interior] = len(props) + index.reshape(-1, 3)
    new = np.zeros((len(props) + len(ids), 13), dtype="f")
    new[: len(props), :5] = props
    new[len(props) :, :3] = props[ids, :3]
    new[len(props) :, 3:5] = swatch
    new[:, 9] = 1
    used, remap = np.unique(tri, return_inverse=True)
    if not np.isfinite(new).all():
        raise ValueError("Nonfinite result")
    return (
        new[used],
        remap.reshape(-1, 3),
        dict(
            volume_loss=float(loss),
            removed_fragments=gone,
            caps=int(interior.sum()),
            overlap=float(overlap),
        ),
    )


def recess(source, target, swatch, *, open_base=False):
    def edit(data, faces, doc, nodes, raw):
        tools = []
        for key in sorted(NAMES):
            node = nodes[key]
            (prim,) = doc.meshes[node.mesh].primitives
            pts = array(doc, raw, prim.attributes.POSITION, "<f4", 3)
            pivot = np.asarray(nodes["Bone" + key].translation)
            tools.append(envelope(pts, pivot, open_base=open_base))
        return carve(data, faces, tools, swatch)

    return edit_body(source, target, edit)
