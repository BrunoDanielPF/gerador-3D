"""Measure unresolved fallback after the standard fill on copies of older models."""

from pathlib import Path
import sys
import json
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_flow_godot import HOME, ROOT, update, godot, evaluate, ANGLES
from private_studio.paint import proposals

from scripts.beta_reserve import IDS
from private_studio.chroma import variants as bound, regional
from app.asset_attributes import load_paint_mesh

OUT = ROOT / "data/experiments/material"
MODES = ["anchored", "chroma", "seen", "missing", "both", "field"]


def run():
    items = []
    report = {}
    src = OUT / "source"
    src.mkdir(parents=True, exist_ok=True)
    for k in IDS:
        f = HOME / k
        _, variants = proposals(f, "model")
        mesh = load_paint_mesh(f / "model.glb")
        global_modes, global_stats = bound(f, "model", variants["anchored"])
        variants["chroma"] = global_modes["gaps"]
        local, stats = regional(f, "model", mesh, variants["anchored"])
        variants.update(local)
        stats["global"] = global_stats
        row = report[k] = stats
        print(k, row, flush=True)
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
    sheet = Image.new("RGB", (1000, 2050), "#edf2f5")
    for i, label in enumerate(
        ["Referência", "Preenchimento", "Regiões locais", "Superfície 3D"]
    ):
        ImageDraw.Draw(sheet).text(
            (125 + 250 * i, 25),
            label,
            font=ImageFont.truetype("arial.ttf", 20),
            anchor="mm",
            fill="#15364f",
        )
    for i, k in enumerate(IDS):
        frames = [
            np.asarray(Image.open(OUT / f"renders/{k}-{m}.png").convert("RGBA"))
            for m in MODES
        ]
        views = report[k]["views"] = {}
        for j, role in enumerate(ANGLES):
            x, y = j % 4 * 768, j // 4 * 768
            pics = [a[y : y + 768, x : x + 768] for a in frames]
            with Image.open(HOME / k / "references" / (role + ".png")) as f:
                target, _, _, scores = evaluate(np.array(f.convert("RGBA")), pics)
            views[role] = dict(zip(MODES, scores))
            if j == 1:
                for col, pic in enumerate([target, pics[0], pics[4], pics[5]]):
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
    mobile = Image.new("RGB", (750, 1550), "#edf2f5")
    for n, col in enumerate((0, 1, 3)):
        mobile.paste(sheet.crop((col * 250, 0, col * 250 + 250, 1550)), (n * 250, 0))
    mobile.save(OUT / "mobile.png")
    (ROOT / "docs/experimentos/material.json").write_text(
        json.dumps(report, indent=2) + "\n"
    )


if __name__ == "__main__":
    run()
