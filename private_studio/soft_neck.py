"""Experimental continuous head rotation for broad standing silhouettes."""

import numpy as np
import pygltflib as gl
from app.rigid_parts import evidence


def locate(mesh, views, front):
    heads = evidence(views, "head")
    if len(heads) < 6 or not {"front", "left", "right"} <= heads.keys():
        return
    w, h, d = mesh.extents
    if h <= 0 or not 0.85 < w / h < 1.2 or d > 0.85 * h:
        return
    mask = np.asarray(front.convert("RGBA").resize((512, 512)))[:, :, 3] > 127
    y, x = np.nonzero(mask)
    if not len(y) or np.ptp(y) < 64:
        return
    a, _, b, c = heads["front"]["box"]
    chin = (y.max() - c) / np.ptp(y)
    if not 0.58 < chin < 0.86 or abs(a + b - x.max() - x.min()) > 0.16 * np.ptp(x):
        return
    xyz = np.asarray(mesh.vertices)
    t = (xyz[:, 1] - mesh.bounds[0, 1]) / h
    # Locate the top of the outstretched arms, away from the central head.
    mid = mesh.bounds.mean(0)[0]
    arms = []
    for sign in [-1, 1]:
        band = t[(xyz[:, 0] - mid) * sign > 0.3 * h]
        if len(band) < 12:
            return
        arms.append(np.quantile(band, 0.99))
    if abs(arms[0] - arms[1]) > 0.055:
        return
    shoulder = max(arms)
    if not 0.59 < shoulder < 0.84 or abs(shoulder - chin) > 0.12:
        return
    upper = xyz[t > shoulder + 0.045]
    if (
        len(upper) < 50
        or not 0.12 * h < np.ptp(upper[:, 0]) < 0.37 * h
        or np.ptp(upper[:, 2]) > 0.46 * h
    ):
        return
    options = []
    for level in np.linspace(shoulder + 0.01, shoulder + 0.075, 14):
        band = xyz[abs(t - level) < 0.008]
        if len(band) < 12:
            continue
        span = np.ptp(band, axis=0) / h
        if 0.045 < span[0] < 0.29 and 0.04 < span[2] < 0.35:
            center = (band.min(0) + band.max(0)) / 2
            if abs(center[0] - mid) < 0.07 * h:
                options.append((span[0] + span[2], level, center))
    if not options:
        return
    _, level, p = min(options)
    p[1] = mesh.bounds[0, 1] + level * h
    return dict(
        pivot=p.tolist(),
        start=float(mesh.bounds[0, 1] + h * shoulder),
        length=float(0.105 * h),
    )


def blend(xyz, plan):
    t = np.clip((xyz[:, 1] - plan["start"]) / plan["length"], 0, 1)
    return t * t * (3 - 2 * t)


def packed(doc, index, kind, n):
    acc = doc.accessors[index]
    view = doc.bufferViews[acc.bufferView]
    if view.byteStride or acc.sparse or acc.componentType != kind:
        raise ValueError("Unexpected layout")
    return np.frombuffer(
        doc.binary_blob(),
        dtype={gl.FLOAT: "<f4", gl.UNSIGNED_INT: "<u4", gl.UNSIGNED_SHORT: "<u2"}[kind],
        count=acc.count * n,
        offset=(view.byteOffset or 0) + (acc.byteOffset or 0),
    ).reshape(-1, n)


def write(source, target, plan, degrees):
    doc = gl.GLTF2.load(str(source))
    if (
        doc.animations
        or doc.skins
        or len(doc.nodes) != 2
        or doc.nodes[0].children != [1]
        or doc.nodes[1].mesh != 0
        or any(n.matrix or n.translation or n.rotation or n.scale for n in doc.nodes)
        or len(doc.meshes[0].primitives) != 1
    ):
        raise ValueError("Expected static identity mesh")
    prim = doc.meshes[0].primitives[0]
    attr = prim.attributes
    xyz = packed(doc, attr.POSITION, gl.FLOAT, 3).astype(float)
    faces = packed(
        doc, prim.indices, doc.accessors[prim.indices].componentType, 1
    ).reshape(-1, 3)
    weights = blend(xyz, plan)
    pivot = np.asarray(plan["pivot"])
    if (
        not 0 < degrees <= 8
        or not np.isfinite(weights).all()
        or weights.min() != 0
        or weights.max() != 1
        or not np.isfinite(pivot).all()
    ):
        raise ValueError("Unsafe rotation")
    # Reject excessive local strain even for a single edge.
    a, b = faces.flatten(), np.roll(faces, 1, axis=1).flatten()
    dist = np.linalg.norm(xyz[a] - xyz[b], axis=1)
    ok = dist > 1e-6
    worst = 0.0
    for angle in (-degrees, degrees):
        c, s = np.cos(np.radians(angle)), np.sin(np.radians(angle))
        moved = xyz + weights[:, None] * (
            (xyz - pivot) @ np.array([[c - 1, 0, -s], [0, 0, 0], [s, 0, c - 1]])
        )
        worst = max(
            worst,
            float(
                abs(
                    np.linalg.norm(moved[a] - moved[b], axis=1)[ok] / dist[ok] - 1
                ).max()
            ),
        )
    if not np.isfinite(worst) or worst > 0.12:
        raise ValueError("Excessive stretch")
    original = doc.binary_blob()
    data = bytearray(original)

    def add(values, kind, component=gl.FLOAT, bounds=False):
        v = np.asarray(values, dtype="<f4" if component == gl.FLOAT else "<u2")
        data.extend(bytes(-len(data) % 4))
        doc.bufferViews.append(
            gl.BufferView(buffer=0, byteOffset=len(data), byteLength=v.nbytes)
        )
        data.extend(v.tobytes())
        acc = gl.Accessor(
            bufferView=len(doc.bufferViews) - 1,
            componentType=component,
            count=len(v),
            type=kind,
        )
        if bounds:
            acc.min, acc.max = [0.0], [2.0]
        doc.accessors.append(acc)
        return len(doc.accessors) - 1

    attr.JOINTS_0 = add(np.tile([0, 1, 0, 0], (len(xyz), 1)), "VEC4", gl.UNSIGNED_SHORT)
    attr.WEIGHTS_0 = add(np.c_[1 - weights, weights, np.zeros((len(xyz), 2))], "VEC4")
    doc.nodes[0].children.append(2)
    doc.nodes[1].skin = 0
    doc.nodes.extend(
        [
            gl.Node(name="BoneBody", children=[3]),
            gl.Node(name="BoneHead", translation=pivot.tolist()),
        ]
    )
    inv = np.eye(4)
    inv[:3, 3] = -pivot
    doc.skins = [
        gl.Skin(
            joints=[2, 3],
            skeleton=2,
            inverseBindMatrices=add([np.eye(4).flatten(), inv.T.flatten()], "MAT4"),
        )
    ]
    t = np.linspace(0, 2, 17)
    half = np.radians(degrees) * 0.5 * np.sin(t * np.pi)
    rot = np.c_[0 * t, np.sin(half), 0 * t, np.cos(half)]
    doc.animations = [
        gl.Animation(
            name="Motion",
            channels=[
                gl.AnimationChannel(
                    sampler=0, target=gl.AnimationChannelTarget(node=3, path="rotation")
                )
            ],
            samplers=[
                gl.AnimationSampler(
                    input=add(t[:, None], "SCALAR", bounds=True),
                    output=add(rot, "VEC4"),
                )
            ],
        )
    ]
    doc.buffers[0].byteLength = len(data)
    doc.set_binary_blob(bytes(data))
    doc.save_binary(str(target))
    if not gl.GLTF2.load(str(target)).binary_blob().startswith(original):
        raise ValueError("Changed source")
    return worst
