"""Compare one physical stroke per eye to independent multiview projections."""

import json
from pathlib import Path
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_eye_clean import (
    CASES,
    ROOT,
    BASE,
    OUT,
    load_paint_mesh,
    detect,
    references,
    align,
)
from private_studio.eye_placement import place
from private_studio.eye_rays import tracks, surface, depths_for
from private_studio.drawn_eyes import render, score, panel
from private_studio.alpha_pose import calibrate
from private_studio.paint_package import update


def run():
    results = {}
    sheet = Image.new("RGB", (1400, 1380), "#f0f3f6")
    font = ImageFont.truetype("arial.ttf", 22)
    draw = ImageDraw.Draw(sheet)
    for i, label in enumerate(
        ["Referência", "Oito vistas", "Ponto único", "Recalibrado", "Peso frontal"]
    ):
        draw.text((140 + i * 280, 28), label, font=font, anchor="mm", fill="#17344a")
    for idx, (k, ident) in enumerate(CASES.items()):
        folder = ROOT / "data/models" / ident
        refs = references(folder)
        group = detect(refs)
        if not group:
            results[k] = dict(skip="unrecognized")
            continue
        mesh = load_paint_mesh(folder / "model.glb")
        transforms = {}
        cams = align(mesh, folder, 512, transforms=transforms)
        targets = tracks(group, transforms)
        fit, _ = calibrate(mesh, cams)
        anchors = {}
        for mode, c in [("recalibrated", fit), ("single", cams)]:
            matrices = {r: c[r][0] for r in group}
            depths = depths_for(mesh, matrices)
            anchors[mode] = [surface(t, matrices, depths)[0] for t in targets]
        anchors["robust"] = [
            surface(t, matrices, depths, robust=True)[0] for t in targets
        ]
        clean = Image.open(OUT / (k + "-clean.png"))
        variants = place(
            mesh, clean, refs, group["front"], matrices, depths, transforms, anchors
        )
        result = results[k] = {}
        for col, mode in enumerate(["parallel", "single", "recalibrated", "robust"]):
            stage = (BASE if not col else OUT) / k / mode
            if col:
                stage.mkdir(exist_ok=True, parents=True)
                update(
                    folder,
                    stage,
                    "model.glb",
                    np.array(mesh.visual.material.baseColorTexture.convert("RGB")),
                    variants[mode],
                )
            trial = load_paint_mesh(stage / "model.glb")
            assert (
                np.array_equal(mesh.vertices, trial.vertices)
                and np.array_equal(mesh.faces, trial.faces)
                and np.array_equal(mesh.visual.uv, trial.visual.uv)
            )
            rows = list(render(trial, folder, group))
            result[mode] = {r: score(a, b, boxes) for r, a, b, boxes in rows}
            print(k, mode, [x["overlap"] for x in result[mode].values()], flush=True)
            card = panel(rows)
            card.save(OUT / (k + "-" + mode + ".png"))
            for i in range(3):
                for j in [0, 1] if not col else [1]:
                    x = 137 + j * 323
                    top = 59 + i * 166
                    pic = card.crop((x, top, x + 316, top + 158)).resize((276, 138))
                    sheet.paste(pic, (2 + (col + j) * 280, 57 + idx * 440 + i * 141))
        sheet.save(OUT / "comparison.png")
    (ROOT / "docs/experimentos/eye-placement.json").write_text(
        json.dumps(results, indent=2) + "\n"
    )


if __name__ == "__main__":
    run()
