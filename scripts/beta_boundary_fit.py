"""Compare local boundary fitting with the same parallel projection and gap fill."""

import json
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_eight_projection import (
    HOME,
    ROOT,
    read,
    views,
    measure,
    update,
    godot,
    input_brightness,
)
from private_studio.diagonal_fill import project, parallel_cameras
from private_studio.boundary_fit import register
from app.asset_attributes import load_paint_mesh

OUT = HOME.parent / "boundary-fit"
PRIOR = HOME.parent / "parallel-transfer"
KEYS = list(json.loads((ROOT / "docs/experimentos/parallel-transfer.json").read_text()))


def prepare():
    src = OUT / "source"
    src.mkdir(exist_ok=True, parents=True)
    items = []
    for k in KEYS:
        stage = OUT / k
        stage.mkdir(exist_ok=True)
        job = HOME / "jobs" / k
        mesh = load_paint_mesh(job / "model.glb")
        fitted = register(mesh, parallel_cameras(mesh, job))
        old = np.asarray(mesh.visual.material.baseColorTexture.convert("RGB"))
        with Image.open(job / "diagnostics/model-conflicts.png") as image:
            conflicts = np.asarray(image.convert("RGB"))
        variants, stats = project(mesh, fitted, conflicts, spread=True)
        print(k, stats, flush=True)
        update(job, stage, "model.glb", old, variants["spread"])
        (src / (k + ".glb")).write_bytes((stage / "model.glb").read_bytes())
        items.append(dict(id=k, unlit=True))
    (OUT / "sources.json").write_text(json.dumps(items))
    godot(OUT, "render_beta.gd", [], False)


def audit():
    controls = json.loads(
        (ROOT / "docs/experimentos/parallel-transfer.json").read_text()
    )
    result = {}
    panel = Image.new("RGB", (780, 48 + len(KEYS) * 210), "white")
    draw = ImageDraw.Draw(panel)
    draw.rectangle((0, 0, 780, 48), fill="#173449")
    for j, label in enumerate(["Referência", "Difusão", "Ajuste de borda"]):
        draw.text(
            (130 + 260 * j, 24),
            label,
            anchor="mm",
            fill="white",
            font=ImageFont.truetype("arial.ttf", 21),
        )
    for n, k in enumerate(KEYS):
        old = controls[k]["input_brightness"]
        ref = [input_brightness(v) for v in views(read(HOME, k))]
        before = views(read(PRIOR, k + "-spread"))
        after = views(read(OUT, k))
        rows = [measure(a, b, c) for a, b, c in zip(ref, before, after, strict=True)]
        if [r["original"] for r in rows] != old["spread"]:
            raise ValueError("Inconsistent control " + k)
        # Pick the worst prior view without looking at candidate scores.
        index = int(np.argmax(np.subtract(old["spread"], old["original"])[:, 1]))
        for j, frames in enumerate((ref, before, after)):
            im = Image.fromarray(frames[index])
            im = im.crop(im.getchannel("A").getbbox())
            im.thumbnail((250, 202), Image.Resampling.LANCZOS)
            panel.paste(
                im, (130 + 260 * j - im.width // 2, 153 + 210 * n - im.height // 2), im
            )
        result[k] = dict(
            view=index,
            registered=[r["anchored"] for r in rows],
            target_edges=[r["reference"] for r in rows],
        )
    panel.save(OUT / "comparison.png")
    (ROOT / "docs/experimentos/boundary-fit.json").write_text(
        json.dumps(result, indent=2) + "\n"
    )


if __name__ == "__main__":
    prepare()
    audit()
