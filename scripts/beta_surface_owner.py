"""Compare connected surface transfer with diffusion on the same exports."""

import sys
import json
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_eye_sheet import HOME, ROOT, read, views, update, godot, measure
from private_studio.paint import proposals

OUT = HOME.parent / "surface-owner"
KEYS = [
    "animatedfish__Whale",
    "animatedfish__Shark",
    "spaceships__Spaceship2",
    "survival__Radio",
    "animatedmonster__Slime",
    "kaykit__Barbarian",
]
MODES = ["original", "anchored", "transport"]


def prepare():
    src = OUT / "source"
    src.mkdir(parents=True, exist_ok=True)
    items = []
    report = {}
    for key in KEYS:
        job = HOME / "jobs" / key
        stats, variants = proposals(job, "model", transport=True)
        if not stats:
            raise ValueError(key)
        report[key] = dict(gaps=stats["gaps"], remaining=stats["remaining"])
        for method in MODES:
            tag = key + "-" + method
            folder = OUT / tag
            folder.mkdir(exist_ok=True)
            if method == "original":
                folder = job
            else:
                update(
                    job,
                    folder,
                    "model.glb",
                    np.asarray(variants["original"]),
                    variants[method],
                )
            (src / (tag + ".glb")).write_bytes((folder / "model.glb").read_bytes())
            items.append(dict(id=tag, unlit=True))
        print(key, report[key], flush=True)
    (OUT / "sources.json").write_text(json.dumps(items))
    (OUT / "plan.json").write_text(json.dumps(report))
    godot(OUT, "render_beta.gd", [], False)


def audit():
    report = json.loads((OUT / "plan.json").read_text())
    board = Image.new("RGB", (960, 48 + 220 * len(KEYS)), "white")
    draw = ImageDraw.Draw(board)
    draw.rectangle((0, 0, 960, 48), fill="#173449")
    for j, title in enumerate(["Referência", "Original", "Difusão", "Superfície"]):
        draw.text(
            (120 + 240 * j, 24),
            title,
            anchor="mm",
            font=ImageFont.truetype("arial.ttf", 22),
            fill="white",
        )
    for n, key in enumerate(KEYS):
        ref = views(read(HOME, key))
        frames = [views(read(OUT, key + "-" + method)) for method in MODES]
        for method, frame in zip(MODES, frames, strict=True):
            scores = [
                measure(a, b, c)["anchored"]
                for a, b, c in zip(ref, frames[0], frame, strict=True)
            ]
            report[key][method] = scores
            print(key, method, np.mean(scores, axis=0)[:2])
        for j, frame in enumerate([ref, *frames]):
            pic = Image.fromarray(frame[1])
            pic = pic.crop(pic.getchannel("A").getbbox())
            pic.thumbnail((230, 212), Image.Resampling.LANCZOS)
            board.paste(
                pic,
                (120 + 240 * j - pic.width // 2, 158 + 220 * n - pic.height // 2),
                pic,
            )
    board.save(OUT / "phone.png")
    (ROOT / "docs/experimentos/surface-owner.json").write_text(
        json.dumps(report, indent=2) + "\n"
    )


if __name__ == "__main__":
    prepare()
    audit()
