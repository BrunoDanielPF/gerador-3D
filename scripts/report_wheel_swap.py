"""Publish image comparisons from the serialized rig and package the controls."""

from study_wheel_swap import (
    prior,
    keys,
    run,
    baseline,
    control,
    combine,
    buffers,
    metrics,
    reopen,
)
from study_component_depth import ROOT
from app.local_detail import guarded
import numpy as np
import json
import trimesh
import zipfile
from PIL import Image, ImageFont, ImageDraw

docs = ROOT / "docs/images/wheel-swap"


def image(frame):
    return Image.fromarray(
        frame if frame.dtype == np.uint8 else np.uint8(frame.clip(0, 1) * 255)
    )


def board(rows, head, path):
    w, h = 336, 288
    out = Image.new("RGB", (w * len(head), 54 + h * len(rows)), "#142435")
    pen = ImageDraw.Draw(out)
    font = ImageFont.truetype("arialbd.ttf", 22)
    for i, title in enumerate(head):
        pen.text((w * i + w // 2, 26), title, font=font, anchor="mm", fill="white")
    for j, (label, items) in enumerate(rows):
        frames = [image(f) for f in items]
        bounds = np.array([im.getbbox() for im in frames])
        box = (*bounds[:, :2].min(0), *bounds[:, 2:].max(0))
        for i, im in enumerate(frames):
            im = im.crop(box)
            im.thumbnail((w - 18, h - 56), Image.Resampling.LANCZOS)
            out.paste(
                im,
                (i * w + (w - im.width) // 2, 54 + j * h + (h - 54 - im.height) // 2),
                im,
            )
        pen.text(
            (out.width // 2, 54 + (j + 1) * h - 27),
            label,
            font=font,
            anchor="mm",
            fill="#6cf2cd",
        )
    out.save(docs / path)


def report(k):
    body, _, cams, _, _ = baseline(k)
    refs, base, before = control(k, body, cams, 640)
    shell, frame, wheels = reopen(run / k / "result.glb")
    upper = buffers(shell, cams, 640)
    chassis = combine(upper, buffers(frame, cams, 640))
    tires = buffers(trimesh.util.concatenate(wheels), cams, 640)
    final = combine(chassis, tires)[0]
    after = metrics(final, refs)
    print(before.mean(0), after.mean(0), 100 * (1 - after.mean(0) / before.mean(0)))
    assert guarded(before, after)
    labels = dict(
        front="Frente",
        left="Lateral esquerda",
        back="Traseira",
        right="Lateral direita",
        front_left="Frente 3/4 esquerda",
        front_right="Frente 3/4 direita",
        back_left="Traseira 3/4 esquerda",
        back_right="Traseira 3/4 direita",
    )
    for path, angles in [
        ("comparacao.png", ["front_left", "left", "back_right", "back"]),
        ("outras-vistas.png", ["front", "right", "front_right", "back_left"]),
    ]:
        board(
            [(labels[r], [refs[r], base[0][r], final[r]]) for r in angles],
            ["Referência", "Antes", "Depois"],
            path,
        )
    board(
        [
            (labels[r], [upper[0][r], chassis[0][r], final[r]])
            for r in ["front_left", "back_right"]
        ],
        ["Após o recorte", "Chassi e eixos", "Rodas montadas"],
        "montagem.png",
    )


if __name__ == "__main__":
    docs.mkdir(exist_ok=True, parents=True)
    with zipfile.ZipFile(run / "modelos.zip", "w", zipfile.ZIP_DEFLATED) as archive:
        for k in keys:
            info = json.loads((run / k / "scores.json").read_text())
            if info["accepted"]:
                report(k)
            else:
                assert (run / k / "result.glb").read_bytes() == (
                    prior / k / "result.glb"
                ).read_bytes()
            for name in ["result.glb", "scores.json"]:
                archive.write(run / k / name, k + "/" + name)
    with zipfile.ZipFile(run / "modelos.zip") as archive:
        assert archive.testzip() is None and len(archive.namelist()) == 2 * len(keys)
