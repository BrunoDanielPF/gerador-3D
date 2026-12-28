"""Add an experimental neck to the rigid component rigs from the cargo study."""

from study_cargo import run as source
import numpy as np
import pygltflib as gl
import trimesh

run = source.parent / "look-v1"
names = {"cat": "gato", "capy": "capivara", "fisher": "pescador"}


def read(doc, i):
    a = doc.accessors[i]
    v = doc.bufferViews[a.bufferView]
    cols = {"VEC3": 3, "VEC4": 4, "MAT4": 16}[a.type]
    dtype = {gl.FLOAT: "<f4", gl.UNSIGNED_SHORT: "<u2"}[a.componentType]
    assert not v.byteStride
    return np.frombuffer(
        doc.binary_blob(),
        dtype,
        count=a.count * cols,
        offset=(v.byteOffset or 0) + (a.byteOffset or 0),
    ).reshape(-1, cols)


def build(path, dest, degrees=6):
    doc = gl.GLTF2.load(str(path))
    (skin,) = doc.skins
    (clip,) = doc.animations
    root = doc.nodes[skin.joints[0]]
    parts = {doc.nodes[i].name: i for i in skin.joints[1:]}
    assert root.name == "BoneBody" and set(parts.values()) <= set(root.children)
    assert set(parts) <= {
        "Boneear_minus",
        "Boneear_plus",
        "Bonehat",
        "Bonemuzzle",
        "Boneornament",
        "Bonewhiskers_minus",
        "Bonewhiskers_plus",
    }
    ears = np.array(
        [doc.nodes[parts["Boneear_" + side]].translation for side in ("minus", "plus")]
    )
    span = ears[1, 0] - ears[0, 0]
    center = ears.mean(0)
    center[1] -= span * (0.54 if "Bonehat" in parts else 0.94)
    center[2] += 0.23 * span
    data = bytearray(doc.binary_blob())

    def add(array, kind):
        values = np.asarray(array, dtype="<u2" if array.dtype.kind == "u" else "<f4")
        data.extend(bytes(-len(data) % 4))
        doc.bufferViews.append(
            gl.BufferView(buffer=0, byteOffset=len(data), byteLength=values.nbytes)
        )
        data.extend(values.tobytes())
        doc.accessors.append(
            gl.Accessor(
                bufferView=len(doc.bufferViews) - 1,
                count=len(values),
                type=kind,
                componentType=gl.UNSIGNED_SHORT
                if values.dtype.kind == "u"
                else gl.FLOAT,
            )
        )
        return len(doc.accessors) - 1

    body = next(n for n in doc.nodes if n.name == "Body")
    attr = doc.meshes[body.mesh].primitives[0].attributes
    xyz = read(doc, attr.POSITION)
    ids = read(doc, attr.JOINTS_0).copy()
    weights = read(doc, attr.WEIGHTS_0).copy()
    assert not ids[:, 1:].any() and np.all(weights[:, 0] == 1)
    u = np.clip((xyz[:, 1] - center[1]) / (span * 0.55) + 0.5, 0, 1)
    # Weld seams for connectivity only. Ignore disconnected props above the neck.
    scene = trimesh.load(path, force="scene", process=False)
    mesh = scene.geometry[scene.graph["Body"][1]]
    np.testing.assert_allclose(mesh.vertices, xyz)
    points, mapping = np.unique(xyz.round(6), axis=0, return_inverse=True)
    mapping = mapping.ravel()
    edges = mapping[mesh.edges]
    active = points[:, 1] > center[1] - span * 0.275
    edges = edges[active[edges].all(1)]
    groups = trimesh.graph.connected_components(edges, min_len=2)
    region = np.zeros(len(points), bool)
    for group in groups:
        if abs(points[group, 0].mean() - center[0]) < span * 0.9:
            region[group] = True
    depth = np.clip(((xyz[:, 2] - center[2]) / span + 1.55) / 0.8, 0, 1)
    w = u * u * (3 - 2 * u) * (ids[:, 0] == 0) * region[mapping] * depth
    ids[:, 1] = len(skin.joints)
    weights[:, 0], weights[:, 1] = 1 - w, w
    attr.JOINTS_0 = add(ids, "VEC4")
    attr.WEIGHTS_0 = add(weights, "VEC4")
    inv = np.eye(4)
    inv[:3, 3] = -center
    skin.inverseBindMatrices = add(
        np.vstack([read(doc, skin.inverseBindMatrices), inv.T.flatten()]), "MAT4"
    )
    neck = len(doc.nodes)
    for i in parts.values():
        root.children.remove(i)
        doc.nodes[i].translation = (
            np.array(doc.nodes[i].translation) - center
        ).tolist()
    root.children.append(neck)
    doc.nodes.append(
        gl.Node(
            name="BoneNeck", translation=center.tolist(), children=list(parts.values())
        )
    )
    skin.joints.append(neck)
    clock = clip.samplers[0].input
    angle = (
        np.deg2rad(degrees)
        * np.sin(np.linspace(0, 2 * np.pi, doc.accessors[clock].count))
        / 2
    )
    q = np.zeros((len(angle), 4))
    q[:, 1], q[:, 3] = np.sin(angle), np.cos(angle)
    clip.channels.append(
        gl.AnimationChannel(
            sampler=len(clip.samplers),
            target=gl.AnimationChannelTarget(node=neck, path="rotation"),
        )
    )
    clip.samplers.append(
        gl.AnimationSampler(input=clock, output=add(q, "VEC4"), interpolation="LINEAR")
    )
    doc.buffers[0].byteLength = len(data)
    doc.set_binary_blob(bytes(data))
    doc.save_binary(str(dest))
    check = gl.GLTF2.load(str(dest))
    assert check.binary_blob().startswith(gl.GLTF2.load(str(path)).binary_blob())


if __name__ == "__main__":
    run.mkdir(exist_ok=True)
    for key in names:
        build(source / key / "result.glb", run / (key + ".glb"))
