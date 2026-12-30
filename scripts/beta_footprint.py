"""Measure unresolved fallback after the standard fill on copies of older models."""

from pathlib import Path
import sys
import json
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_flow_godot import HOME, ROOT, update, godot, evaluate, ANGLES
from private_studio.paint import proposals

from scripts.beta_reserve import OUT as PRIOR, IDS

OUT = ROOT / "data/experiments/footprint"
CASES = {"replay__" + k: PRIOR / "replay" / k for k in (IDS[0], IDS[3])}
CASES.update({k: HOME / k for k in IDS})
MODES = ["anchored", "surface", "padding", "confirmed", "aligned", "soft"]


def run():
    items = []
    report = {}
    src = OUT / "source"
    src.mkdir(parents=True, exist_ok=True)
    for k, f in CASES.items():
        stats, variants = proposals(f, "model", boundary=True)
        row = report[k] = {
            "changed": {
                m: int(
                    np.any(
                        np.asarray(variants[m]) != variants["anchored"], axis=2
                    ).sum()
                )
                for m in MODES
            }
        }
        row["assessment"] = {m: stats["scores"][m] for m in MODES + ["original"]}
        print(k, row["changed"], flush=True)
        old = np.asarray(variants["original"])
        for mode in MODES:
            key = k + "-" + mode
            update(f, OUT, "model.glb", old, variants[mode])
            (OUT / "model.glb").replace(src / (key + ".glb"))
            items.append(dict(id=key, unlit=True))
        (OUT / "stats.json").write_text(json.dumps(report))
    (OUT / "sources.json").write_text(json.dumps(items))
    godot(OUT, "render_beta.gd", [], False, force_draw=True)
    review()


def review():
    report = json.loads((OUT / "stats.json").read_text())
    sheet = Image.new("RGB", (1000, 2550), "#edf2f5")
    for i, label in enumerate(
        ["Referência", "Preenchimento", "Sem filtro", "Por câmera"]
    ):
        ImageDraw.Draw(sheet).text(
            (125 + 250 * i, 25),
            label,
            font=ImageFont.truetype("arial.ttf", 20),
            anchor="mm",
            fill="#15364f",
        )
    for i, k in enumerate(CASES):
        frames = [
            np.asarray(Image.open(OUT / f"renders/{k}-{m}.png").convert("RGBA"))
            for m in MODES
        ]
        views = report[k]["views"] = {}
        for j, role in enumerate(ANGLES):
            x, y = j % 4 * 768, j // 4 * 768
            pics = [a[y : y + 768, x : x + 768] for a in frames]
            with Image.open(CASES[k] / "references" / (role + ".png")) as f:
                target, _, _, scores = evaluate(np.array(f.convert("RGBA")), pics)
            views[role] = dict(zip(MODES, scores))
            if j == 1:
                for col, pic in enumerate([target, pics[0], pics[2], pics[4]]):
                    tile = Image.fromarray(pic)
                    tile = tile.crop(tile.getbbox())
                    tile.thumbnail((242, 242))
                    sheet.paste(
                        tile,
                        (
                            125 + 250 * col - tile.width // 2,
                            175 + 250 * i - tile.height // 2,
                        ),
                        tile,
                    )
    sheet.save(OUT / "comparison.png")
    mobile = Image.new("RGB", (800, 1260), "#edf2f5")
    for col, title in enumerate(
        ["Referência", "Preenchimento", "Filtro integral", "Filtro a 25%"]
    ):
        ImageDraw.Draw(mobile).text(
            (100 + 200 * col, 30),
            title,
            font=ImageFont.truetype("arial.ttf", 19),
            anchor="mm",
            fill="#15364f",
        )
    for row, k in enumerate(IDS[:6]):
        with Image.open(HOME / k / "references" / (list(ANGLES)[1] + ".png")) as f:
            ref = f.convert("RGBA")
        tiles = [ref]
        for mode in ("anchored", "aligned", "soft"):
            with Image.open(OUT / f"renders/{k}-{mode}.png") as frame:
                tiles.append(frame.crop((768, 0, 1536, 768)).convert("RGBA"))
        for col, tile in enumerate(tiles):
            tile = tile.crop(tile.getbbox())
            tile.thumbnail((192, 192))
            mobile.paste(
                tile,
                (100 + col * 200 - tile.width // 2, 160 + row * 200 - tile.height // 2),
                tile,
            )
    mobile.save(OUT / "mobile.png")
    (ROOT / "docs/experimentos/footprint.json").write_text(
        json.dumps(report, indent=2) + "\n"
    )


if __name__ == "__main__":
    run()
