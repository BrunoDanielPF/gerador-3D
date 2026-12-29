"""Rebuild static masters flagged by the paired test and compare all game levels."""

import json
import sys
import shutil
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_master_heading import (
    HOME,
    OUT,
    replay,
    run_exclusive,
    read_verified_export,
)
from scripts.beta_manifest import ROOT, sha
from scripts.beta_wheel_review import godot
from scripts.check_silhouette import read, tile, score


def audit(key):
    src = HOME / "jobs" / key
    dst = OUT / key
    base = OUT / "paired" / key
    (base / "source").mkdir(parents=True, exist_ok=True)
    items = []
    result = {}
    for label, folder in [("original", src), ("rotated", dst)]:
        meta = read_verified_export(folder)
        if len(meta["lods"]) != 3:
            raise ValueError("Missing levels")
        result[label] = []
        for i, lod in enumerate(meta["lods"]):
            name = f"{label}-{i}"
            path = folder / lod["file"]
            result[label].append(sha(path))
            shutil.copyfile(path, base / "source" / (name + ".glb"))
            items.append(dict(id=name, unlit=True))
    (base / "sources.json").write_text(json.dumps(items))
    godot(base, "render_beta.gd", [], False)
    board = Image.new("RGB", (840, 48 + 8 * 145), "white")
    draw = ImageDraw.Draw(board)
    draw.rectangle((0, 0, 840, 48), fill="#173449")
    for j, title in enumerate(["Referência", "Original", "Mestre girado"]):
        draw.text(
            (140 + 280 * j, 24),
            title,
            anchor="mm",
            font=ImageFont.truetype("arial.ttf", 22),
            fill="white",
        )
    result["levels"] = []
    for i in range(3):
        atlas = [
            read(HOME, key),
            read(base, f"original-{i}"),
            read(base, f"rotated-{i}"),
        ]
        rows = []
        for v in range(8):
            images = [tile(a, v) for a in atlas]
            rows.append(score(images))
            if i == 0:
                for j, image in enumerate(images):
                    pic = Image.fromarray(image)
                    pic = pic.crop(pic.getchannel("A").getbbox())
                    pic.thumbnail((270, 136), Image.Resampling.LANCZOS)
                    board.paste(
                        pic,
                        (
                            140 + 280 * j - pic.width // 2,
                            120 + 145 * v - pic.height // 2,
                        ),
                        pic,
                    )
        result["levels"].append(np.round(rows, 6).tolist())
        print(key, i, np.mean(rows, axis=0).round(4), flush=True)
    board.save(base / "phone.png")
    return result


def main():
    docs = ROOT / "docs/experimentos"
    records = json.loads((docs / "orientation-guard.json").read_text())
    output = {}
    for key, record in records.items():
        if not record["suggested_degrees"]:
            continue
        src = HOME / "jobs" / key
        if json.loads((src / "request.json").read_text())["animated_parts"]:
            continue
        if replay(src, paired=True) is None:
            output[key] = dict(state="unconfirmed")
        else:
            output[key] = audit(key)
    if not output:
        raise ValueError("Missing controls")
    (docs / "paired-export.json").write_text(json.dumps(output, indent=2) + "\n")


if __name__ == "__main__":
    run_exclusive(main)
