"""Measure the exported rigid animation against the previous matching pose."""

from study_local_detail import (
    previous,
    run,
    load,
    render,
    references,
    joined,
    cases,
    SurfaceRenderer,
)
from fit_local_detail import metrics
from app.part_finish import regional_color
from scipy.spatial.transform import Rotation
import numpy as np
import pygltflib as gl
import trimesh
from PIL import Image
import json
import io
import shutil


def pose(path, index):
    doc = gl.GLTF2.load(str(path))
    data = doc.binary_blob()
    parts = trimesh.load(path, force="scene", process=False).geometry

    def read(i, dtype):
        a = doc.accessors[i]
        v = doc.bufferViews[a.bufferView]
        return np.frombuffer(
            data,
            dtype=dtype,
            count=a.count * 4,
            offset=(v.byteOffset or 0) + (a.byteOffset or 0),
        ).reshape(-1, 4)

    clip = doc.animations[0]
    transforms = {}
    for channel in clip.channels:
        j = doc.skins[0].joints.index(channel.target.node)
        pivot = np.array(doc.nodes[channel.target.node].translation)
        q = read(clip.samplers[channel.sampler].output, "<f4")[index]
        transforms[j] = pivot, Rotation.from_quat(q)
    for name, part in parts.items():
        node = next(n for n in doc.nodes if n.name == name)
        attr = doc.meshes[node.mesh].primitives[0].attributes
        assert np.allclose(read(attr.WEIGHTS_0, "<f4")[:, 0], 1)
        joints = read(attr.JOINTS_0, "<u2")[:, 0]
        xyz = part.vertices.copy()
        for j in np.unique(joints):
            if not j:
                continue
            p, r = transforms[j]
            xyz[joints == j] = r.apply(xyz[joints == j] - p) + p
        part.vertices = xyz
    return joined(parts)


def bake(key, path, cams):
    obj = pose(path, 0)
    frames = render(obj, cams, 512)
    refs = references(key, cams, frames, 512)
    samples = []
    renderer = SurfaceRenderer(obj, uv_pass=True)
    try:
        for role, (_, matrix) in cams.items():
            uv = renderer.render(matrix, 512, positions=True)
            labels = np.array(Image.open(run / key / (role + ".png")))
            raw = np.array(Image.open(run / key / (role + "-base.png")))
            use = (
                (labels == raw)
                & (labels > 0)
                & (uv[:, :, 3] > 0.5)
                & (refs[role][:, :, 3] > 180)
            )
            samples.append(
                (
                    uv[use, :2],
                    labels[use],
                    refs[role][use, :3] - frames[role][use, :3] * 255,
                )
            )
    finally:
        renderer.close()
    atlas = obj.visual.material.baseColorTexture
    pixels = regional_color(atlas, samples, atlas.width)
    image = io.BytesIO()
    pixels.save(image, format="PNG")
    doc = gl.GLTF2.load(str(path))
    assert len(doc.images) == 1
    data = bytearray(doc.binary_blob())
    data.extend(bytes(-len(data) % 4))
    view = doc.bufferViews[doc.images[0].bufferView]
    view.byteOffset = len(data)
    view.byteLength = len(image.getvalue())
    data.extend(image.getvalue())
    doc.set_binary_blob(bytes(data))
    doc.buffers[0].byteLength = len(data)
    doc.save_binary(str(path))


def validate(key):
    old = previous / (key + "0") / "motion.glb"
    dest = run / key
    path = dest / "result.glb"
    backup = dest / "geometry.glb"
    shutil.copyfile(backup, path)
    base, parts, cams = load(key)
    bake(key, path, cams)
    refs = references(key, cams, render(base, cams, 800), 800)
    report = {}
    passed = True
    for i in (0, 1, 2, 3, 4, 6, 8):
        a = render(pose(old, i), cams, 800)
        b = render(pose(path, i), cams, 800)
        control, current = metrics(a, refs), metrics(b, refs)
        change = current - control
        passed &= bool((change <= 0).all())
        report[i] = [control.tolist(), current.tolist()]
        print(key, i, change.mean(0).round(4), change.max(0).round(4), flush=True)
    if not passed:
        shutil.copyfile(old, path)
    (dest / "motion.json").write_text(json.dumps(dict(accepted=passed, samples=report)))


if __name__ == "__main__":
    for k in cases:
        if k != "chest":
            validate(k)
