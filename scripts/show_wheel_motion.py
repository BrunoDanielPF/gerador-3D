"""Render exported Roll quaternions with removable inspection marks on the tires."""

from report_wheel_swap import run, docs, baseline, reopen, buffers, combine, image
from app.wheel_motion import NAMES
import pygltflib as gl
import numpy as np
import trimesh
from PIL import Image, ImageDraw, ImageFont


def preview(k, run=run, docs=docs):
    path = run / k / "result.glb"
    shell, chassis, wheels = reopen(path)
    doc = gl.GLTF2.load(str(path))
    clip = doc.animations[0]
    data = doc.binary_blob()
    keys = {}
    for ch in clip.channels:
        track = clip.samplers[ch.sampler]
        ac = doc.accessors[track.output]
        offset = doc.bufferViews[ac.bufferView].byteOffset
        keys[doc.nodes[ch.target.node].name] = np.frombuffer(
            data, "<f4", offset=offset, count=ac.count * 4
        ).reshape(-1, 4)
    _, _, cams, _, _ = baseline(k)
    cam = {"left": cams["left"]}
    fixed = combine(buffers(shell, cam, 720), buffers(chassis, cam, 720))
    images = []
    font = ImageFont.truetype("arialbd.ttf", 19)
    for index in range(len(keys["Front"])):
        parts = []
        for name, w in zip(NAMES, wheels, strict=True):
            axis = w.bounds.mean(0)
            q = keys[name][index]
            transform = trimesh.transformations.quaternion_matrix(np.roll(q, 1))
            transform[:3, 3] = axis - transform[:3, :3] @ axis
            parts.append(w.copy().apply_transform(transform))
            for sign in (-1, 1):
                mark = trimesh.creation.icosphere(
                    subdivisions=2, radius=w.extents[1] * 0.039
                )
                mark.visual.vertex_colors = [54, 252, 201, 255]
                mark.apply_translation(
                    axis + [sign * w.extents[0] * 0.505, w.extents[1] * 0.38, 0]
                )
                parts.append(mark.apply_transform(transform))
        rendered = combine(fixed, buffers(trimesh.util.concatenate(parts), cam, 720))[
            0
        ]["left"]
        frame = image(rendered)
        out = Image.new("RGB", (720, 512), "#142435")
        out.paste(frame, (0, -125), frame)
        pen = ImageDraw.Draw(out)
        pen.text(
            (360, 485),
            "Pontos verdes indicam a rotação de cada roda",
            font=font,
            anchor="mm",
            fill="#6cf2cd",
        )
        images.append(out)
    docs.mkdir(exist_ok=True, parents=True)
    images[0].save(
        docs / "giro.gif",
        save_all=True,
        append_images=images[1:],
        duration=[60] * 32 + [500],
        loop=0,
        disposal=2,
    )


if __name__ == "__main__":
    preview("tricycle")
