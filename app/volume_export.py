"""Append painted closed components without re-encoding the original GLB."""

import numpy as np
import pygltflib as gl
import trimesh


def append_parts(source, dest, additions, textured):
    doc = gl.GLTF2.load(str(source))
    blob = bytearray(doc.binary_blob())

    def accessor(values, kind, component=gl.FLOAT):
        blob.extend(bytes(-len(blob) % 4))
        offset = len(blob)
        blob.extend(values.tobytes())
        doc.bufferViews.append(
            gl.BufferView(buffer=0, byteOffset=offset, byteLength=values.nbytes)
        )
        flat = values.reshape(len(values), -1)
        doc.accessors.append(
            gl.Accessor(
                bufferView=len(doc.bufferViews) - 1,
                componentType=component,
                count=len(values),
                type=kind,
                min=flat.min(0).tolist(),
                max=flat.max(0).tolist(),
            )
        )
        return len(doc.accessors) - 1

    parents = {child: i for i, n in enumerate(doc.nodes) for child in n.children}
    for index, (owner, obj) in enumerate(additions):
        name = f"Volume_{owner}_{index}"
        parent = next(
            (i for i, n in enumerate(doc.nodes) if n.name == "Bone" + owner), None
        )
        if doc.skins and parent is None:
            raise ValueError("Missing parent joint")
        offset = np.zeros(3)
        i = parent
        while i is not None:
            node = doc.nodes[i]
            if node.rotation or node.scale or node.matrix:
                raise ValueError("Only translation-only rest poses supported")
            offset += np.array(node.translation or [0, 0, 0])
            i = parents.get(i)
        rgb = np.asarray(obj.visual.vertex_colors[:, :3]) / 255.0
        if textured:
            rgb = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
        attrs = gl.Attributes(
            POSITION=accessor((obj.vertices - offset).astype("<f4"), "VEC3"),
            NORMAL=accessor(obj.vertex_normals.astype("<f4"), "VEC3"),
            COLOR_0=accessor(rgb.astype("<f4"), "VEC3"),
        )
        prim = gl.Primitive(
            attributes=attrs,
            indices=accessor(
                obj.faces.ravel().astype("<u4"), "SCALAR", gl.UNSIGNED_INT
            ),
        )
        doc.meshes.append(gl.Mesh(name=name, primitives=[prim]))
        if parent is not None:
            doc.nodes[parent].children.append(len(doc.nodes))
        else:
            doc.scenes[doc.scene or 0].nodes.append(len(doc.nodes))
        doc.nodes.append(
            gl.Node(name=name, mesh=len(doc.meshes) - 1, extras={"owner": owner})
        )
    doc.buffers[0].byteLength = len(blob)
    doc.set_binary_blob(bytes(blob))
    doc.save_binary(str(dest))


def read_parts(path, textured):
    doc = gl.GLTF2.load(str(path))
    blob = doc.binary_blob()

    def array(i, width, dtype="<f4"):
        ac = doc.accessors[i]
        view = doc.bufferViews[ac.bufferView]
        return np.frombuffer(
            blob,
            dtype,
            count=ac.count * width,
            offset=(view.byteOffset or 0) + (ac.byteOffset or 0),
        ).reshape(-1, width)

    scene = trimesh.load(path, force="scene", process=False)
    parts = []
    for node in doc.nodes:
        if not (node.name or "").startswith("Volume_"):
            continue
        prim = doc.meshes[node.mesh].primitives[0]
        rgb = array(prim.attributes.COLOR_0, 3)
        if textured:
            rgb = np.where(
                rgb <= 0.0031308, rgb * 12.92, 1.055 * rgb ** (1 / 2.4) - 0.055
            )
        matrix, key = scene.graph[node.name]
        obj = scene.geometry[key].copy().apply_transform(matrix)
        obj.visual.vertex_colors = np.uint8(np.rint(rgb * 255).clip(0, 255))
        if not obj.is_volume:
            raise ValueError("Open component after export")
        parts.append(obj)
    return parts
