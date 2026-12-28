"""Compare the GLBs reopened from the cargo study with their controls."""

from study_cargo import (
    run,
    previous,
    baseline,
    control,
    buffers,
    combine,
    keys,
    reopen,
    metrics,
    guarded,
    source,
)
from report_wheel_swap import board, ROOT
from show_wheel_motion import preview
from PIL import Image
from scipy.spatial.transform import Rotation
import pygltflib as gl
import numpy as np
import trimesh
import json
import zipfile

docs = ROOT / "docs/images/cargo"
docs.mkdir(exist_ok=True, parents=True)


def assembled(k):
    _, _, cams, _, _ = baseline(k)
    refs, old = control(k, 640, cams)
    a, f, w = reopen(run / k / "result.glb")
    new = combine(
        buffers(a, cams, 640), buffers(trimesh.util.concatenate([f, *w]), cams, 640)
    )[0]
    x, y = metrics(old, refs), metrics(new, refs)
    print(k, 100 * (1 - y.mean(0) / x.mean(0)))
    assert guarded(x, y)
    for i, rs in enumerate(
        [
            ["front_left", "left", "back_right", "back"],
            ["front", "right", "front_right", "back_left"],
        ]
    ):
        labels = [
            [
                "Frente 3/4 esquerda",
                "Lateral esquerda",
                "Traseira 3/4 direita",
                "Traseira",
            ],
            [
                "Frente",
                "Lateral direita",
                "Frente 3/4 direita",
                "Traseira 3/4 esquerda",
            ],
        ][i]
        board(
            [(name, [refs[r], old[r], new[r]]) for name, r in zip(labels, rs)],
            ["Referência", "Antes", "Depois"],
            docs / ("triciclo" + str(i) + ".png"),
        )


def pairs(k):
    _, _, cams, _, _ = baseline(k)
    wheels = trimesh.load(run / k / "axles.glb", force="mesh", process=False)
    r = "front_left"
    frame = buffers(wheels, {r: cams[r]}, 640)[0][r]
    with np.load(source / k / "frames.npz") as z:
        return (
            "Gato" if k == "cat" else "Capivara",
            [z["ref_" + r], z["new_" + r], frame],
        )


def portrait(k, size=384):
    _, _, cams, _, _ = baseline(k)
    path = run / k / "result.glb"
    doc = gl.GLTF2.load(str(path))
    clip = doc.animations[0]
    blob = doc.binary_blob()
    scene = trimesh.load(path, force="scene", process=False)
    poses = []
    r = "front_left"
    for index in range(33):
        for channel in clip.channels:
            node = doc.nodes[channel.target.node]
            ac = doc.accessors[clip.samplers[channel.sampler].output]
            offset = doc.bufferViews[ac.bufferView].byteOffset
            q = np.frombuffer(blob, "<f4", count=4, offset=offset + 16 * index)
            mat = np.eye(4)
            mat[:3, :3] = Rotation.from_quat(q).as_matrix()
            mat[:3, 3] = node.translation
            scene.graph.update(
                frame_from=scene.graph.transforms.parents[node.name],
                frame_to=node.name,
                matrix=mat,
            )
        poses.append(buffers(scene.to_geometry(), {r: cams[r]}, size)[0][r])
    assert not np.array_equal(poses[0], poses[1])
    return ("Coelho" if k == "rabbit" else "Urso", poses)


def mobile_previews():
    docs.mkdir(parents=True, exist_ok=True)
    for key in ("rabbit", "bear"):
        name, poses = portrait(key, size=768)
        images = [Image.fromarray(np.uint8(p.clip(0, 1) * 255)) for p in poses]
        del poses
        # One crop for the whole clip keeps the camera still during the gesture.
        boxes = [im.getchannel("A").getbbox() for im in images]
        x, y, right, bottom = zip(*boxes)
        box = min(x), min(y), max(right), max(bottom)
        frames = []
        for im in images:
            crop = im.crop(box)
            crop.thumbnail((600, 720), Image.Resampling.LANCZOS)
            frame = Image.new("RGB", (640, 760), "#142435")
            frame.paste(crop, ((640 - crop.width) // 2, (760 - crop.height) // 2), crop)
            frames.append(frame)
        frames[0].save(
            docs / f"{name.lower()}.gif",
            save_all=True,
            append_images=frames[1:],
            duration=60,
            loop=0,
            disposal=2,
        )


if __name__ == "__main__":
    mobile_previews()
    assembled("tricycle")
    preview("tricycle", run, docs)
    board(
        [pairs(k) for k in ["cat", "capy"]],
        ["Referência", "Preservado", "Eixos em teste"],
        docs / "eixos.png",
    )
    portraits = [portrait(k) for k in ["rabbit", "bear"]]
    frames = []
    for index in range(33):
        sheet = Image.new("RGB", (768, 384), "#142435")
        for i, (_, poses) in enumerate(portraits):
            im = Image.fromarray(np.uint8(poses[index].clip(0, 1) * 255))
            sheet.paste(im, (384 * i, 0), im)
        frames.append(sheet)
    frames[0].save(
        docs / "gestos.gif",
        save_all=True,
        append_images=frames[1:],
        duration=60,
        loop=0,
        disposal=2,
    )
    board(
        [(name, [frames[i] for i in (0, 8, 24)]) for name, frames in portraits],
        ["Repouso", "0,5 segundo", "1,5 segundo"],
        docs / "gestos.png",
    )
    with zipfile.ZipFile(run / "modelos.zip", "w", zipfile.ZIP_DEFLATED) as archive:
        for k in keys:
            folder = run / k
            info = json.loads((folder / "scores.json").read_text())
            if not info.get("upper_accepted") and not info.get("look"):
                assert (folder / "result.glb").read_bytes() == (
                    previous / k / "result.glb"
                ).read_bytes()
            for name in ["result.glb", "scores.json"]:
                archive.write(folder / name, k + "/" + name)
    with zipfile.ZipFile(run / "modelos.zip") as archive:
        assert archive.testzip() is None
