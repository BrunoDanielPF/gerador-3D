"""Partition skinned triangles by distance from the wheel axis and hub."""

import copy
import numpy as np
from .tire import NAMES, array, gl


def classify(xyz, faces, pivot):
    delta = xyz.astype(float) - pivot
    radius = np.linalg.norm(delta[:, 1:], axis=1)
    size = radius.max()
    if size <= 0 or not np.isfinite(delta).all() or abs(pivot[0]) < size:
        raise ValueError("Invalid wheel")
    radial = radius / size
    outer = delta[:, 0] * np.sign(pivot[0]) / size
    center = (radial < 0.7) & (outer > 0)
    if not center.any():
        raise ValueError("Missing hub")
    # Never paint a triangle touching the engraved outer face of the hub.
    edge = np.percentile(outer[center], 10) - 0.15 if center.sum() >= 6 else 0.0
    safe = (radial > 0.8) | (outer < min(edge, 0.3))
    selected = safe[faces].all(1)
    if not selected.any() or selected.all():
        raise ValueError("Ambiguous wheel")
    return selected


def fixed_band(xyz, faces, wheels):
    """Require every vertex inside one wheel envelope and below the central sill."""
    if len(wheels) != 4:
        raise ValueError("Expected four wheels")
    center = np.mean([p[2] for p, r in wheels])
    radius = np.median([r for p, r in wheels])
    central = xyz[np.abs(xyz[:, 2] - center) < radius * 0.65]
    if len(central) < 6:
        raise ValueError("Missing sill")
    floor = float(central[:, 1].min())
    if not 0.3 * radius < floor < 1.2 * radius:
        raise ValueError("Ambiguous floor")
    selected = np.zeros(len(faces), bool)
    for origin, r in wheels:
        lateral = xyz[:, 0] * np.sign(origin[0])
        distance = np.linalg.norm(xyz[:, 1:] - origin[1:], axis=1)
        valid = (
            (distance < 1.45 * r)
            & (lateral > 0.45 * abs(origin[0]))
            & (xyz[:, 1] < min(0.94 * floor, 0.69 * r))
        )
        selected |= valid[faces].all(1)
    return selected


def separate(source, dest, color, *, fixed=False):
    if source.resolve() == dest.resolve():
        raise ValueError("Use a copy")
    rgb = np.array(color, dtype=float, copy=True)
    if (
        rgb.shape != (3,)
        or not np.isfinite(rgb).all()
        or rgb.min() < 0
        or rgb.max() > 90
    ):
        raise ValueError("Invalid tire sample")
    rgb /= 255
    linear = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    doc = gl.GLTF2.load(str(source))
    original = doc.binary_blob()
    data = bytearray(original)
    nodes = {n.name: n for n in doc.nodes}
    if not NAMES <= nodes.keys():
        raise ValueError("Missing wheel")
    mat = len(doc.materials)
    doc.materials.append(
        gl.Material(
            name="TireRubber",
            pbrMetallicRoughness=gl.PbrMetallicRoughness(
                baseColorFactor=[*linear.tolist(), 1.0],
                roughnessFactor=1.0,
                metallicFactor=0.0,
            ),
        )
    )

    def indices(faces):
        raw = np.ascontiguousarray(faces, dtype="<u4").ravel()
        data.extend(bytes(-len(data) % 4))
        doc.bufferViews.append(
            gl.BufferView(
                buffer=0,
                byteOffset=len(data),
                byteLength=raw.nbytes,
                target=gl.ELEMENT_ARRAY_BUFFER,
            )
        )
        data.extend(raw.tobytes())
        doc.accessors.append(
            gl.Accessor(
                bufferView=len(doc.bufferViews) - 1,
                componentType=gl.UNSIGNED_INT,
                count=len(raw),
                type="SCALAR",
            )
        )
        return len(doc.accessors) - 1

    report = {}
    wheels = []
    for name in sorted(NAMES) + (["Body"] if fixed else []):
        node = nodes[name]
        if node.skin != 0 or sum(n.mesh == node.mesh for n in doc.nodes) != 1:
            raise ValueError("Shared mesh")
        mesh = doc.meshes[node.mesh]
        (prim,) = mesh.primitives
        if (
            prim.mode not in (None, 4)
            or prim.attributes.TEXCOORD_0 is None
            or prim.attributes.JOINTS_0 is None
        ):
            raise ValueError("Invalid skin")
        dtype = {gl.UNSIGNED_SHORT: "<u2", gl.UNSIGNED_INT: "<u4"}[
            doc.accessors[prim.indices].componentType
        ]
        xyz = array(doc, original, prim.attributes.POSITION, "<f4", 3)
        faces = array(doc, original, prim.indices, dtype, 1).reshape(-1, 3)
        if name == "Body":
            sel = fixed_band(xyz, faces, wheels)
            if not sel.any():
                continue
        else:
            pivot = np.asarray(nodes["Bone" + name].translation)
            wheels.append(
                (pivot, float(np.linalg.norm(xyz[:, 1:] - pivot[1:], axis=1).max()))
            )
            sel = classify(xyz, faces, pivot)
        tread = copy.deepcopy(prim)
        tread.material = mat
        prim.indices = indices(faces[~sel])
        tread.indices = indices(faces[sel])
        mesh.primitives.append(tread)
        report[name] = dict(tread=int(sel.sum()), preserved=int((~sel).sum()))
    doc.buffers[0].byteLength = len(data)
    doc.set_binary_blob(bytes(data))
    doc.save_binary(str(dest))
    if not gl.GLTF2.load(str(dest)).binary_blob().startswith(original):
        raise ValueError("Source changed")
    return report


def choose(reports):
    """Select one treatment for all levels. Reject even one worse frame."""
    choice = "previous"
    best = 0.0
    for method, levels in reports.items():
        if len(levels) != 3:
            continue
        gains = []
        for row in levels:
            mean = np.asarray(row["mean"], float)
            worst = np.asarray(row["worst"], float)
            if (
                mean.shape != (3, 3)
                or worst.shape != (3,)
                or not np.isfinite(mean).all()
                or not np.isfinite(worst).all()
                or row["lost"]
                or worst[0] != 0
                or np.any(worst[1:] > 0)
                or np.any(mean[2, 1:] > mean[1, 1:])
            ):
                break
            gains.append(mean[1, 2] - mean[2, 2])
        if len(gains) == 3 and min(gains) > best:
            choice, best = method, min(gains)
    return choice
