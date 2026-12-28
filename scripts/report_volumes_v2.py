"""Compare exported volumes and show where the silhouette has changed."""

import json
import zipfile
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from study_volumes_v2 import run, previous, keys
from study_component_depth import ROOT
from fit_local_detail import roles
from app.local_detail import guarded
import pygltflib as gl

docs = ROOT / "docs/images/volume-parts"
names = dict(
    owl="Coruja",
    seal="Foca",
    cat="Gato",
    capy="Capivara",
    radio="Rádio",
    fisher="Pescador",
    robot="Robô",
    tricycle="Triciclo",
    bear="Urso",
    rabbit="Coelho",
    chest="Baú",
)


def verify(k):
    info = json.loads((run / k / "scores.json").read_text())
    src = previous / k / "result.glb"
    dst = run / k / "result.glb"
    a, b = [np.array(info[t]) for t in ("before", "after")]
    if info["owners"]:
        assert guarded(a, b)
        old, new = [gl.GLTF2.load(str(f)) for f in (src, dst)]
        assert old.animations == new.animations and old.skins == new.skins
        assert new.binary_blob().startswith(old.binary_blob())
        assert len(new.meshes) == len(old.meshes) + len(info["owners"])
    else:
        assert src.read_bytes() == dst.read_bytes()
    print(
        k,
        info["owners"],
        info["triangles"],
        (100 * (1 - b.mean(0) / a.mean(0))).round(3),
        flush=True,
    )
    return info


def board(group, table, path):
    w, h = 290, 296
    canvas = Image.new("RGB", (w * 4, h * len(group) + 48), "#122235")
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.truetype("arialbd.ttf", 21)
    for i, title in enumerate(("Referência", "Antes", "Depois", "Área adicionada")):
        draw.text((w * i + w // 2, 23), title, font=font, anchor="mm", fill="white")
    for row, k in enumerate(group):
        info = table[k]
        delta = np.array(info["before"]) - np.array(info["after"])
        r = roles[np.argmax(delta[:, 0])] if info["owners"] else "front_left"
        with np.load(run / k / "frames.npz") as data:
            ref = data["ref_" + r]
            old, new = [
                np.uint8(data[t + "_" + r].clip(0, 1) * 255) for t in ("old", "new")
            ]
        change = new.copy()
        change[:, :, :3] //= 3
        change[(new[:, :, 3] > 127) & (old[:, :, 3] < 128)] = [37, 255, 187, 255]
        images = [Image.fromarray(a) for a in (ref, old, new, change)]
        boxes = np.array([im.getbbox() for im in images])
        box = (*boxes[:, :2].min(0), *boxes[:, 2:].max(0))
        for i, im in enumerate(images):
            im = im.crop(box)
            im.thumbnail((w - 12, h - 52), Image.Resampling.LANCZOS)
            canvas.paste(
                im,
                (w * i + (w - im.width) // 2, 50 + h * row + (h - 50 - im.height) // 2),
                im,
            )
        gain = 100 * delta[:, 0].sum() / np.array(info["before"])[:, 0].sum()
        text = (
            names[k]
            + "   •   "
            + (
                f"{gain:.2f}% menos erro de silhueta".replace(".", ",")
                if info["owners"]
                else "original preservado"
            )
        )
        draw.text(
            (w * 2, 48 + h * (row + 1) - 24),
            text,
            font=font,
            anchor="mm",
            fill="#60eec5",
        )
    canvas.save(docs / path)


if __name__ == "__main__":
    docs.mkdir(exist_ok=True, parents=True)
    results = {k: verify(k) for k in keys}
    for label, group in [
        ("ganhos", [k for k in keys if results[k]["owners"]]),
        ("controles", [k for k in keys if not results[k]["owners"]]),
    ]:
        board(group, results, label + ".png")
    with zipfile.ZipFile(run / "modelos.zip", "w", zipfile.ZIP_DEFLATED) as out:
        for k in keys:
            for f in ("result.glb", "scores.json"):
                out.write(run / k / f, k + "/" + f)
    with zipfile.ZipFile(run / "modelos.zip") as z:
        assert z.testzip() is None
