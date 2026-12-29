"""Measure selectivity and Godot rendering across three mesh levels."""

from pathlib import Path
import sys
import json
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_recess import (
    HOME,
    ROOT,
    OUT as TRIAL,
    load_paint_mesh,
    image_and_buffer,
    read,
    tile,
    update,
    measure,
    godot,
    eye_band,
    repair,
    sha,
)

FEATHER = "--feather" in sys.argv
OUT = TRIAL / ("feather" if FEATHER else "levels")


def prepare():
    cohort = list(
        json.loads((ROOT / "docs/experimentos/camera-usage.json").read_text())
    ) + ["ships__Lifeboat", "survival__Compass_Open"]
    items = []
    report = {}
    src = OUT / "source"
    src.mkdir(exist_ok=True, parents=True)
    for k in cohort:
        job = HOME / "jobs" / k
        report[k] = []
        for level, filename in enumerate(
            ["model.glb", "model-lod1.glb", "model-lod2.glb"]
        ):
            path = job / filename
            mesh = load_paint_mesh(path)
            old = image_and_buffer(path)[0]
            texture, stats = repair(mesh, job, Image.fromarray(old), feather=FEATHER)
            stats["sha256"] = sha(path)
            report[k].append(stats)
            if stats["reason"] != "applied":
                if not np.array_equal(old, np.asarray(texture)):
                    raise ValueError(k)
                continue
            stage = OUT / k
            stage.mkdir(exist_ok=True)
            update(job, stage, filename, old, texture)
            for suffix, model in [("base", path), ("repair", stage / filename)]:
                tag = f"{k}-{level}-{suffix}"
                (src / (tag + ".glb")).write_bytes(model.read_bytes())
                items.append(dict(id=tag, unlit=True))
        print(k, [r["reason"] for r in report[k]], flush=True)
    (OUT / "report.json").write_text(json.dumps(report))
    (OUT / "sources.json").write_text(json.dumps(items))
    if items:
        godot(OUT, "render_beta.gd", [], False)


def audit():
    report = json.loads((OUT / "report.json").read_text())
    for k, levels in report.items():
        if not any(r["reason"] == "applied" for r in levels):
            continue
        ref = read(HOME, k)
        board = Image.new("RGB", (810, 1130), "white")
        draw = ImageDraw.Draw(board)
        draw.rectangle((0, 0, 810, 49), fill="#173449")
        for col, title in enumerate(["Referência", "Original", "Com relevo"]):
            draw.text(
                (135 + 270 * col, 25),
                title,
                anchor="mm",
                font=ImageFont.truetype("arial.ttf", 24),
                fill="white",
            )
        for i, r in enumerate(levels):
            if r["reason"] != "applied":
                continue
            before, after = [
                read(OUT, f"{k}-{i}-{name}") for name in ("base", "repair")
            ]
            r["views"] = [
                measure(tile(ref, j), tile(before, j), tile(after, j)) for j in range(8)
            ]
            if k == "cutemonsters__Skull":
                r["bands"] = [
                    [eye_band(tile(im, j)) for im in (ref, before, after)]
                    for j in (0, 1, 2, 6, 7)
                ]
            for line, j in enumerate([0, 1, 2, 7] if i == 0 else []):
                for col, im in enumerate((ref, before, after)):
                    pic = Image.fromarray(tile(im, j))
                    pic = pic.crop(pic.getchannel("A").getbbox())
                    pic.thumbnail((263, 263), Image.Resampling.LANCZOS)
                    board.paste(
                        pic,
                        (
                            135 + 270 * col - pic.width // 2,
                            185 + 270 * line - pic.height // 2,
                        ),
                        pic,
                    )
        if levels[0]["reason"] == "applied":
            board.save(OUT / (k + ".png"))
    (
        ROOT
        / "docs/experimentos"
        / ("recess-feather.json" if FEATHER else "recess-lod.json")
    ).write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    prepare()
    audit()
