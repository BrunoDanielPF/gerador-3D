"""Reproduce lost mouth ink and compare UV rollback on the exported GLBs."""

from pathlib import Path
import sys
import json
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_surface_consensus import (
    OUT as BEFORE,
    ROOT,
    CASES,
    load_paint_mesh,
    godot,
    update,
)
from scripts.beta_arc_compare import evaluate, ANGLES
from private_studio.facial_ink import preserve, locate
from private_studio.drawn_eyes import references, detect

OUT = BEFORE.parent / "facial-ink"


def run():
    src = OUT / "source"
    src.mkdir(parents=True, exist_ok=True)
    rows = {}
    items = []
    for k, name in CASES.items():
        folder = ROOT / "data/models" / name
        for i in range(3):
            key = f"{k}-{i}"
            prior = BEFORE / "source"
            model = prior / f"{key}-baseline.glb"
            mesh = load_paint_mesh(model)
            raw = load_paint_mesh(
                prior / f"{key}-repair.glb"
            ).visual.material.baseColorTexture.convert("RGB")
            fixed, info = preserve(mesh, folder, raw)
            rows[key] = dict(info=info)
            print(key, info, flush=True)
            if not info:
                assert fixed is raw
                continue
            old = np.asarray(mesh.visual.material.baseColorTexture.convert("RGB"))
            update(prior, OUT, model.name, old, fixed)
            (OUT / model.name).replace(src / (key + ".glb"))
            items.append(dict(id=key, unlit=True))
    (OUT / "sources.json").write_text(json.dumps(items))
    (OUT / "plan.json").write_text(json.dumps(rows))
    if items:
        godot(OUT, "render_beta.gd", [], False)
    review()


def review():
    rows = json.loads((OUT / "plan.json").read_text())
    sheet = Image.new("RGB", (960, 1030), "#edf2f5")
    draw = ImageDraw.Draw(sheet)
    for col, title in enumerate(["Referência", "Antes", "Remoção", "Proteção"]):
        draw.text(
            (120 + 240 * col, 25),
            title,
            font=ImageFont.truetype("arial.ttf", 22),
            anchor="mm",
            fill="#15364f",
        )
    line = 0
    for k, name in CASES.items():
        folder = ROOT / "data/models" / name
        group = detect(references(folder))
        center = None
        for i in range(3):
            key = f"{k}-{i}"
            row = rows[key]
            if not row["info"]:
                continue
            paths = [
                BEFORE / f"renders/{key}-{mode}.png" for mode in ["baseline", "repair"]
            ] + [OUT / f"renders/{key}.png"]
            images = [np.asarray(Image.open(p).convert("RGBA")) for p in paths]
            for j, role in enumerate(ANGLES):
                x, y = j % 4 * 768, j // 4 * 768
                pics = [a[y : y + 768, x : x + 768] for a in images]
                with Image.open(folder / "references" / (role + ".png")) as im:
                    target, scale, offset, scores = evaluate(
                        np.array(im.convert("RGBA")), pics
                    )
                row[role] = dict(zip(["base", "repair", "fixed"], scores))
                if j == 0:
                    eyes = (
                        np.array([f["center"] for f in group["front"]]) * scale + offset
                    )
                    span = np.linalg.norm(eyes[1] - eyes[0])
                    if not i:
                        location = locate(pics[0], eyes, row["info"]["kind"])
                        if location is not None:
                            center = (location[0] - eyes.mean(0)) / span
                    if center is not None:
                        u, v = eyes.mean(0) + center * span
                        y0, x0 = np.mgrid[:768, :768]
                        band = (abs(x0 - u) < 0.3 * span) & (abs(y0 - v) < 0.19 * span)
                        for mode, pic in zip(["repair", "fixed"], pics[1:]):
                            row[role][mode]["muzzle_changed"] = int(
                                np.any(pic[band] != pics[0][band], axis=1).sum()
                            )
                if not i and j < 3:
                    u, v = np.rint(
                        np.mean([a["center"] for a in group[role]], axis=0) * scale
                        + offset
                    ).astype(int)
                    for col, pic in enumerate([target, *pics]):
                        tile = Image.fromarray(pic).crop(
                            (u - 119, v - 55, u + 119, v + 105)
                        )
                        sheet.paste(tile, (1 + 240 * col, 52 + 163 * line), tile)
                    line += 1
    sheet.save(OUT / "comparison.png")
    (ROOT / "docs/experimentos/facial-ink.json").write_text(
        json.dumps(rows, indent=2) + "\n"
    )


if __name__ == "__main__":
    run()
