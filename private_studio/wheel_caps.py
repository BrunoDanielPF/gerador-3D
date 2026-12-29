"""Independent inner surface material for rigid wheel splits with verified cap UV."""

import copy
import numpy as np
from .tire import gl, array, NAMES


def partition(uv, indices, swatch):
    if (
        uv.ndim != 2
        or uv.shape[1] != 2
        or indices.ndim != 2
        or indices.shape[1] != 3
        or not np.isfinite(uv).all()
        or indices.size == 0
        or indices.min() < 0
        or indices.max() >= len(uv)
    ):
        raise ValueError("Invalid UV topology")
    selected = (uv[indices] == swatch).all((1, 2))
    if (
        not selected.any()
        or selected.all()
        or np.intersect1d(indices[selected], indices[~selected]).size
    ):
        raise ValueError("Unverified interior")
    return indices[~selected], indices[selected]


def isolate(source, dest, swatch, rgb):
    if (
        source.resolve() == dest.resolve()
        or np.shape(rgb) != (3,)
        or not np.isfinite(rgb).all()
        or np.min(rgb) < 0
        or np.max(rgb) > 90
    ):
        raise ValueError("Invalid cap material")
    doc = gl.GLTF2.load(str(source))
    raw = bytearray(doc.binary_blob())
    color = np.array(rgb, dtype=float) / 255
    linear = np.where(color <= 0.04045, color / 12.92, ((color + 0.055) / 1.055) ** 2.4)
    mid = len(doc.materials)
    doc.materials.append(
        gl.Material(
            name="WheelInterior",
            doubleSided=True,
            pbrMetallicRoughness=gl.PbrMetallicRoughness(
                baseColorFactor=[*linear.tolist(), 1.0],
                metallicFactor=0,
                roughnessFactor=1,
            ),
        )
    )
    counts = {}
    for node in doc.nodes:
        if node.mesh is None:
            continue
        obj = doc.meshes[node.mesh]
        (prim,) = obj.primitives
        if (
            prim.mode != 4
            or doc.accessors[prim.indices].componentType != gl.UNSIGNED_INT
        ):
            raise ValueError("Expected triangles")
        uv = array(doc, raw, prim.attributes.TEXCOORD_0, "<f4", 2).copy()
        indices = array(doc, raw, prim.indices, "<u4", 1).reshape(-1, 3).copy()
        outer, inner = partition(uv, indices, swatch)
        other = copy.deepcopy(prim)
        other.material = mid
        obj.primitives.append(other)
        for part, tri in [(prim, outer), (other, inner)]:
            raw.extend(bytes(-len(raw) % 4))
            doc.bufferViews.append(
                gl.BufferView(
                    buffer=0,
                    byteOffset=len(raw),
                    byteLength=tri.nbytes,
                    target=gl.ELEMENT_ARRAY_BUFFER,
                )
            )
            raw.extend(tri.tobytes())
            doc.accessors.append(
                gl.Accessor(
                    bufferView=len(doc.bufferViews) - 1,
                    componentType=gl.UNSIGNED_INT,
                    count=tri.size,
                    type="SCALAR",
                )
            )
            part.indices = len(doc.accessors) - 1
        counts[node.name] = len(inner)
    if set(counts) != NAMES | {"Body"}:
        raise ValueError("Unexpected rig")
    doc.buffers[0].byteLength = len(raw)
    doc.set_binary_blob(bytes(raw))
    doc.save_binary(str(dest))
    return counts
