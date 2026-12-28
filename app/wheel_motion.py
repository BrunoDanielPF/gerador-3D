"""Export a rigid chassis and three local-space rolling wheels to GLB."""

import numpy as np
import trimesh
import pygltflib as gl

NAMES = ("Front", "RearLeft", "RearRight")


def save(path, shell, fixed, moving):
    scene = trimesh.Scene()
    scene.add_geometry(shell, node_name="Shell", geom_name="Shell")
    scene.add_geometry(
        trimesh.util.concatenate(fixed), node_name="Frame", geom_name="Frame"
    )
    for name, obj in zip(NAMES, moving, strict=True):
        pivot = obj.bounds.mean(0)
        scene.add_geometry(
            obj.copy().apply_translation(-pivot),
            node_name=name,
            geom_name=name,
            transform=trimesh.transformations.translation_matrix(pivot),
        )
    scene.export(path)
    doc = gl.GLTF2.load(str(path))
    blob = bytearray(doc.binary_blob())

    def floats(values, kind):
        x = np.array(values, dtype="<f4")
        blob.extend(bytes(-len(blob) % 4))
        doc.bufferViews.append(
            gl.BufferView(buffer=0, byteOffset=len(blob), byteLength=x.nbytes)
        )
        blob.extend(x.tobytes())
        doc.accessors.append(
            gl.Accessor(
                bufferView=len(doc.bufferViews) - 1,
                componentType=gl.FLOAT,
                count=len(x),
                type=kind,
                min=x.min(0).tolist(),
                max=x.max(0).tolist(),
            )
        )
        return len(doc.accessors) - 1

    times = np.linspace(0, 2, 33)
    clock = floats(times[:, None], "SCALAR")
    animation = gl.Animation(name="Roll", channels=[], samplers=[])
    distance = 2 * np.pi * max(w.extents[1] / 2 for w in moving)
    for index, node in enumerate(doc.nodes):
        if node.name not in (*NAMES, "Frame"):
            continue
        obj = scene.geometry[node.name]
        srgb = obj.visual.vertex_colors[:, :3] / 255.0
        linear = np.where(
            srgb <= 0.04045, srgb / 12.92, ((srgb + 0.055) / 1.055) ** 2.4
        )
        prim = doc.meshes[node.mesh].primitives[0]
        prim.attributes.COLOR_0 = floats(linear, "VEC3")
        if node.name == "Frame":
            continue
        node.matrix = None
        node.translation = scene.graph[node.name][0][:3, 3].tolist()
        half = distance * times / (2 * obj.extents[1])
        keys = np.column_stack((np.sin(half), np.zeros((len(half), 2)), np.cos(half)))
        animation.channels.append(
            gl.AnimationChannel(
                sampler=len(animation.samplers),
                target=gl.AnimationChannelTarget(node=index, path="rotation"),
            )
        )
        animation.samplers.append(
            gl.AnimationSampler(
                input=clock, output=floats(keys, "VEC4"), interpolation="LINEAR"
            )
        )
    doc.animations = [animation]
    doc.buffers[0].byteLength = len(blob)
    doc.set_binary_blob(bytes(blob))
    doc.save_binary(str(path))


def reopen(path):
    scene = trimesh.load(path, force="scene", process=False)
    doc = gl.GLTF2.load(str(path))
    blob = doc.binary_blob()
    result = {}
    for node in doc.nodes:
        if node.mesh is None:
            continue
        mat, name = scene.graph[node.name]
        part = scene.geometry[name].copy().apply_transform(mat)
        if node.name != "Shell":
            ac = doc.accessors[doc.meshes[node.mesh].primitives[0].attributes.COLOR_0]
            view = doc.bufferViews[ac.bufferView]
            rgb = np.frombuffer(
                blob, "<f4", count=ac.count * 3, offset=view.byteOffset
            ).reshape(-1, 3)
            srgb = np.where(
                rgb <= 0.0031308, 12.92 * rgb, 1.055 * rgb ** (1 / 2.4) - 0.055
            )
            part.visual.vertex_colors = np.uint8(np.rint(srgb.clip(0, 1) * 255))
        result[node.name] = part
    return result["Shell"], result["Frame"], [result[name] for name in NAMES]
