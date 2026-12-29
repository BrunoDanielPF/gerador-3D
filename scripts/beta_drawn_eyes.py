"""Offline evaluation of eye ownership. Never changes source packages."""

import hashlib
from pathlib import Path
import json
import sys

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.experiment_facial_tracks import CASES, ROOT
from private_studio.drawn_eyes import detect, references, render, score, panel
from private_studio.diagonal_fill import parallel_cameras, project
from private_studio.paint_package import update
from app.asset_attributes import load_paint_mesh

OUT = ROOT / "data/experiments/drawn-eyes"


def remove(image, boxes):
    pixels = np.array(image)
    mask = np.zeros(pixels.shape[:2], "uint8")
    for x, y, w, h in boxes:
        cv2.rectangle(
            mask, (int(x) - 1, int(y) - 1), (int(x + w) + 1, int(y + h) + 1), 255, -1
        )
    mask[cv2.cvtColor(pixels, cv2.COLOR_RGBA2GRAY) > 100] = 0
    pixels[:, :, :3] = cv2.inpaint(
        pixels[:, :, :3],
        cv2.dilate(mask, np.ones((3, 3), "uint8")),
        3,
        cv2.INPAINT_TELEA,
    )
    return Image.fromarray(pixels)


def run():
    OUT.mkdir(exist_ok=True, parents=True)
    jobs = sorted((ROOT / "data/experiments/beta-v1/jobs").iterdir())
    assert len(jobs) == 100
    results = dict(
        scanned=len(jobs),
        hits=[j.name for j in jobs if detect(references(j))],
        models={},
    )
    sheet = Image.new("RGB", (1100, 1040), "#edf2f6")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.truetype("arial.ttf", 22)
    for i, title in enumerate(
        ["Referência", "Original", "Oito vistas", "Olhos só da frente"]
    ):
        draw.text((245 + 242 * i, 28), title, fill="#193249", anchor="mm", font=font)
    for k, ident in CASES.items():
        folder = ROOT / "data/models" / ident
        source = folder / "model.glb"
        digest = hashlib.sha256(source.read_bytes()).hexdigest()
        group = detect(references(folder))
        entry = results["models"][k] = dict(source=digest, features=group, scores={})
        if not group:
            continue
        mesh = load_paint_mesh(source)
        old = mesh.visual.material.baseColorTexture.convert("RGB")
        conflict = np.array(
            Image.open(folder / "diagnostics/model-conflicts.png").convert("RGB")
        )
        baseline = []
        cameras = parallel_cameras(mesh, folder)
        for col, mode in enumerate(["original", "parallel", "front_only"]):
            print(k, mode, flush=True)
            if col:
                if col == 2:
                    for role, _, _, boxes in baseline[1:]:
                        im, pose, matrix = cameras[role]
                        cameras[role] = (remove(im, boxes), pose, matrix)
                variants, _ = project(
                    mesh, cameras, conflict, spread=True, retain_mask=True
                )
                new = Image.composite(old, variants["spread"], variants["isolated"])
                stage = OUT / k / mode
                stage.mkdir(exist_ok=True, parents=True)
                update(folder, stage, "model.glb", np.asarray(old), new)
                trial = load_paint_mesh(stage / "model.glb")
            else:
                trial = mesh
            rows = list(render(trial, folder, group))
            if not col:
                baseline = rows
            entry["scores"][mode] = {r: score(a, b, boxes) for r, a, b, boxes in rows}
            card = panel(rows)
            card.save(OUT / f"{k}-{mode}.png")
            for i in range(3):
                y = 54 + list(CASES).index(k) * 328 + i * 105
                if i == 0:
                    draw.text(
                        (5, y + 45),
                        dict(capy="Capivara", cat="Gato", fisher="Pescador")[k],
                        font=font,
                        fill="#193249",
                    )
                for j in [0, 1] if not col else [1]:
                    x = 137 + j * 323
                    top = 59 + i * 166
                    sheet.paste(
                        card.crop((x, top, x + 316, top + 158)).resize((204, 102)),
                        (143 + (col + j) * 242, y),
                    )
        assert hashlib.sha256(source.read_bytes()).hexdigest() == digest
        sheet.save(OUT / "comparison.png")
    (ROOT / "docs/experimentos/drawn-eyes.json").write_text(
        json.dumps(results, indent=2) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    run()
