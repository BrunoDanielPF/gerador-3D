"""Combine regional depth with single eye placement and keep cameras fixed."""

from pathlib import Path
import sys
import json
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_eye_placement import (
    CASES,
    ROOT,
    OUT,
    BASE,
    load_paint_mesh,
    align,
    detect,
    references,
    tracks,
    depths_for,
    surface,
    place,
    render,
    score,
    panel,
    update,
)
from private_studio.eye_depth import export


def run():
    plans = json.loads((ROOT / "docs/experimentos/eye-rays.json").read_text())
    sheet = Image.new("RGB", (1120, 1380), "#f0f3f6")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.truetype("arial.ttf", 22)
    for i, label in enumerate(
        ["Referência", "Oito vistas", "Ponto único", "Com profundidade"]
    ):
        draw.text((140 + i * 280, 28), label, font=font, anchor="mm", fill="#17344a")
    results = {}
    for idx, (k, ident) in enumerate(CASES.items()):
        folder = ROOT / "data/models" / ident
        refs = references(folder)
        group = detect(refs)
        if not group:
            results[k] = dict(skip="unrecognized")
            continue
        mesh = load_paint_mesh(folder / "model.glb")
        t = {}
        cams = align(mesh, folder, 512, transforms=t)
        targets = tracks(group, t)
        matrices = {r: cams[r][0] for r in group}
        result = results[k] = {}
        plan = plans[k]["plan"]
        paths = [("parallel", BASE / k / "parallel"), ("robust", OUT / k / "robust")]
        if plan:
            stage = OUT / k / "depth"
            stage.mkdir(parents=True, exist_ok=True)
            export(
                folder / "model.glb",
                stage / "model.glb",
                plan,
                "joined",
                transport_tangents=True,
            )
            revised = load_paint_mesh(stage / "model.glb")
            depths = depths_for(revised, matrices)
            anchors = {
                "robust": [
                    surface(a, matrices, depths, robust=True)[0] for a in targets
                ]
            }
            clean = Image.open(OUT / (k + "-clean.png"))
            tex = place(
                revised, clean, refs, group["front"], matrices, depths, t, anchors
            )["robust"]
            dst = OUT / k / "combined"
            dst.mkdir(exist_ok=True)
            update(
                stage,
                dst,
                "model.glb",
                np.array(mesh.visual.material.baseColorTexture.convert("RGB")),
                tex,
            )
            paths.append(("combined", dst))
        else:
            draw.text(
                (980, idx * 440 + 260),
                "Sem ajuste",
                anchor="mm",
                font=font,
                fill="#17344a",
            )
        for col, (mode, src) in enumerate(paths):
            trial = load_paint_mesh(src / "model.glb")
            assert np.array_equal(mesh.faces, trial.faces) and np.array_equal(
                mesh.visual.uv, trial.visual.uv
            )
            rows = list(render(trial, folder, group, fixed=(cams, t)))
            result[mode] = {r: score(a, b, boxes) for r, a, b, boxes in rows}
            print(k, mode, [x["overlap"] for x in result[mode].values()], flush=True)
            card = panel(rows)
            if mode == "combined":
                card.save(OUT / (k + "-combined.png"))
            for i in range(3):
                for j in [0, 1] if not col else [1]:
                    x = 137 + j * 323
                    top = 59 + i * 166
                    pic = card.crop((x, top, x + 316, top + 158)).resize((276, 138))
                    sheet.paste(pic, (2 + (col + j) * 280, 57 + idx * 440 + i * 141))
    sheet.save(OUT / "combined.png")
    (ROOT / "docs/experimentos/eye-combined.json").write_text(
        json.dumps(results, indent=2) + "\n"
    )


if __name__ == "__main__":
    run()
