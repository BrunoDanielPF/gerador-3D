"""Rigid head and ear hierarchy for segmented characters with independent facial nodes."""

import numpy as np
import pygltflib as gl
import trimesh


def articulate(source, dest):
    doc = gl.GLTF2.load(str(source))
    scene = trimesh.load(source, force="scene", process=False)
    if doc.animations or doc.skins:
        return False
    children = {n.name: i for i, n in enumerate(doc.nodes) if n.mesh is not None}
    ears = [n for n in children if n.startswith("ear")]
    if len(ears) != 2 or not {"body", "head", "muzzle", "nose"} <= children.keys():
        return False
    if any(
        doc.nodes[i].matrix
        or doc.nodes[i].translation
        or doc.nodes[i].rotation
        or doc.nodes[i].scale
        for i in children.values()
    ):
        return False
    owners = [
        node for node in doc.nodes if set(children.values()) <= set(node.children)
    ]
    if len(owners) != 1:
        return False
    world = owners[0]

    def bounds(key):
        return scene.geometry[scene.graph[key][1]].bounds

    def group(name, parent, pivot):
        index = len(doc.nodes)
        doc.nodes.append(gl.Node(name=name, translation=pivot.tolist()))
        parent.children.append(index)
        return index

    def attach(label, parent, offset):
        index = children[label]
        world.children.remove(index)
        doc.nodes[index].translation = (-offset).tolist()
        doc.nodes[parent].children.append(index)

    neck = bounds("head").mean(0)
    neck[1] = (bounds("head")[0, 1] + bounds("body")[1, 1]) / 2
    head = group("NeckPivot", world, neck)
    for label in children:
        if label in ["head", "muzzle", "nose"] or label.startswith("eye"):
            attach(label, head, neck)
    tracks = [(head, np.array([0.0, 1.0, 0.0]), 0.095)]
    for label in ears:
        pivot = bounds(label).mean(0)
        pivot[1] = bounds(label)[0, 1] + np.ptp(bounds(label)[:, 1]) * 0.15
        sign = 1 if pivot[0] > neck[0] else -1
        index = group(
            "EarRight" if sign == 1 else "EarLeft", doc.nodes[head], pivot - neck
        )
        attach(label, index, pivot)
        tracks.append((index, np.array([0.0, 0.0, 1.0]), sign * 0.09))
    blob = bytearray(doc.binary_blob())

    def add(array, kind):
        values = array.astype("<f4")
        blob.extend(bytes(-len(blob) % 4))
        doc.bufferViews.append(
            gl.BufferView(buffer=0, byteOffset=len(blob), byteLength=values.nbytes)
        )
        doc.accessors.append(
            gl.Accessor(
                bufferView=len(doc.bufferViews) - 1,
                componentType=gl.FLOAT,
                count=len(values),
                type=kind,
                min=values.min(0).tolist(),
                max=values.max(0).tolist(),
            )
        )
        blob.extend(values.tobytes())
        return len(doc.accessors) - 1

    clip = gl.Animation(name="Look", samplers=[], channels=[])
    times = np.linspace(0, 2, 33)[:, None]
    clock = add(times, "SCALAR")
    for i, (node, axis, limit) in enumerate(tracks):
        half = 0.5 * limit * np.sin(np.pi * times * (1 if i == 0 else 2.5))
        keys = np.column_stack([np.sin(half) * axis, np.cos(half)])
        clip.samplers.append(
            gl.AnimationSampler(
                input=clock, output=add(keys, "VEC4"), interpolation="LINEAR"
            )
        )
        clip.channels.append(
            gl.AnimationChannel(
                sampler=i, target=gl.AnimationChannelTarget(node=node, path="rotation")
            )
        )
    doc.animations.append(clip)
    doc.buffers[0].byteLength = len(blob)
    doc.set_binary_blob(bytes(blob))
    doc.save_binary(str(dest))
    after = trimesh.load(dest, force="scene", process=False)
    for name in children:
        np.testing.assert_allclose(
            after.graph[name][0], scene.graph[name][0], atol=1e-6
        )
        np.testing.assert_array_equal(
            after.geometry[after.graph[name][1]].vertices,
            scene.geometry[scene.graph[name][1]].vertices,
        )
    return True
