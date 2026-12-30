"""Validate one fixed example per category with the engine, ignoring selection scores."""

from pathlib import Path
import sys
import shutil
import json
import cv2
import numpy as np
from PIL import Image, ImageFont, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_flow import OUT, HOME, ROOT, CASES, trial, load_paint_mesh
from scripts.beta_arc_compare import ANGLES, evaluate
from private_studio.paint_package import update
from scripts.beta_wheel_review import godot


def first_cases():
    first = {}
    for c in CASES:
        first.setdefault(c["category"], c["id"])
    return first


def run(gaps=False):
    cv2.setNumThreads(2)
    items = []
    stage = OUT / ("gaps" if gaps else "godot")
    src = stage / "source"
    src.mkdir(parents=True, exist_ok=True)
    for category, k in first_cases().items():
        folder = HOME / k
        if gaps:
            from private_studio.paint import proposals
            from private_studio.flow_paint import gaps_only

            stats, variants = proposals(folder, "model")
            with Image.open(folder / "diagnostics/model-conflicts.png") as im:
                diag = np.array(im.convert("RGB"))
            raw = variants["original"]
            filled = variants["anchored"]
            textures, _, _ = trial(
                load_paint_mesh(folder / "model.glb"), folder, base_texture=filled
            )
            textures = {
                key: gaps_only(raw, filled, v, diag) for key, v in textures.items()
            }
            textures["anchored"] = filled
            textures["original"] = raw
        else:
            textures, _, _ = trial(load_paint_mesh(folder / "model.glb"), folder)
        for mode, tex in textures.items():
            tag = f"{category}-{mode}"
            dest = src / (tag + ".glb")
            if mode == "original":
                shutil.copyfile(folder / "model.glb", dest)
            else:
                update(folder, stage, "model.glb", np.array(textures["original"]), tex)
                (stage / "model.glb").replace(dest)
            items.append(dict(id=tag, unlit=True))
        print(k, flush=True)
    (stage / "sources.json").write_text(json.dumps(items))
    godot(stage, "render_beta.gd", [], False)
    review(gaps)


def review(gaps=False):
    stage = OUT / ("gaps" if gaps else "godot")
    modes = ["original", "direct", "flow", "tone"] + (["anchored"] if gaps else [])
    sheet = Image.new("RGB", (1100, 1160), "#edf2f5")
    draw = ImageDraw.Draw(sheet)
    for col, title in enumerate(
        (
            ["Referência", "Original", "Preenchida", "Direta", "Alinhada"]
            if gaps
            else ["Referência", "Original", "Direta", "Alinhada", "Tons"]
        )
    ):
        draw.text(
            (110 + 220 * col, 24),
            title,
            font=ImageFont.truetype("arial.ttf", 21),
            anchor="mm",
            fill="#15364f",
        )
    results = {}
    mobile = Image.new("RGB", (960, 1630), "#edf2f5")
    labels = ["Referência", "Original", "Preenchida" if gaps else "Alinhada"]
    for col, title in enumerate(labels):
        ImageDraw.Draw(mobile).text(
            (160 + 320 * col, 22),
            title,
            font=ImageFont.truetype("arial.ttf", 23),
            anchor="mm",
            fill="#15364f",
        )
    for i, (category, k) in enumerate(first_cases().items()):
        row = results[k] = {}
        frames = [
            np.asarray(
                Image.open(stage / f"renders/{category}-{mode}.png").convert("RGBA")
            )
            for mode in modes
        ]
        for j, role in enumerate(ANGLES):
            x, y = j % 4 * 768, j // 4 * 768
            pics = [a[y : y + 768, x : x + 768] for a in frames]
            with Image.open(HOME / k / "references" / (role + ".png")) as f:
                target, _, _, scores = evaluate(np.asarray(f.convert("RGBA")), pics)
            row[role] = dict(zip(modes, scores))
            if j == 1:
                for col, pic in enumerate(
                    [target, pics[0], pics[-1] if gaps else pics[2]]
                ):
                    tile = Image.fromarray(pic)
                    box = tile.getbbox()
                    inset = tile.crop(box)
                    inset.thumbnail((308, 304), Image.Resampling.LANCZOS)
                    mobile.paste(
                        inset,
                        (
                            col * 320 + 160 - inset.width // 2,
                            46 + 316 * i + 158 - inset.height // 2,
                        ),
                        inset,
                    )
                for col, pic in enumerate(
                    [target, pics[0], pics[-1], pics[1], pics[2]]
                    if gaps
                    else [target, *pics]
                ):
                    tile = Image.fromarray(pic)
                    tile.thumbnail((219, 219))
                    sheet.paste(tile, (col * 220, 50 + i * 220), tile)
    sheet.save(stage / "comparison.png")
    mobile.save(stage / "mobile.png")
    (
        ROOT
        / (
            "docs/experimentos/flow-gaps.json"
            if gaps
            else "docs/experimentos/flow-godot.json"
        )
    ).write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    run("--gaps" in sys.argv)
