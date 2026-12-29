"""Compare the existing private studio candidate with a single-material repair."""

from pathlib import Path
import sys
import json
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_palette_line import (
    OUT as BASE,
    HOME,
    ROOT,
    read,
    views,
    update,
    measure,
    clean,
    estimate,
    godot,
)
from private_studio.paint import proposals, recorded_paint_masks

OUT = BASE / "controls"
KEYS = ["furniture__Lamp", "rpgcharacters__Wizard", "animatedfish__Dolphin"]


def prepare():
    src = OUT / "source"
    src.mkdir(exist_ok=True, parents=True)
    items = []
    report = {}
    for k in KEYS:
        job = HOME / "jobs" / k
        mid = estimate(job)
        report[k] = []
        for i, stem in enumerate(["model", "model-lod1", "model-lod2"]):
            stats, options = proposals(job, stem)
            method = "anchored"
            if (
                np.mean(stats["scores"][method], 0)[0]
                >= np.mean(stats["scores"]["original"], 0)[0]
            ):
                method = stats["selected"]
            old = np.asarray(options["original"])
            with Image.open(
                job / "diagnostics" / (stem + "-conflicts.png")
            ) as diagnostic:
                seen, missing, protected = recorded_paint_masks(
                    np.asarray(diagnostic.convert("RGB"))
                )
            im, count = clean(old, mid, missing & ~seen & ~protected)
            if ((im != old).any(2) & (seen | protected | ~missing)).any():
                raise ValueError("Unsupported change")
            report[k].append(dict(method=method, changed=count))
            for label, atlas in [
                ("studio", options[method]),
                ("line", Image.fromarray(im)),
            ]:
                stage = OUT / k / label
                stage.mkdir(exist_ok=True, parents=True)
                update(job, stage, stem + ".glb", old, atlas)
                tag = f"{k}-{i}-{label}"
                (src / (tag + ".glb")).write_bytes(
                    (stage / (stem + ".glb")).read_bytes()
                )
                items.append(dict(id=tag, unlit=True))
            print(k, stem, method, flush=True)
    (OUT / "sources.json").write_text(json.dumps(items))
    (OUT / "plan.json").write_text(json.dumps(report))
    godot(OUT, "render_beta.gd", [], False)


def audit():
    report = json.loads((OUT / "plan.json").read_text())
    board = Image.new("RGB", (840, 48 + 314 * len(KEYS)), "white")
    d = ImageDraw.Draw(board)
    d.rectangle((0, 0, 840, 48), fill="#173449")
    for j, t in enumerate(["Referência", "Original", "Estúdio", "Paleta"]):
        d.text(
            (105 + 210 * j, 24),
            t,
            anchor="mm",
            fill="white",
            font=ImageFont.truetype("arial.ttf", 22),
        )
    for n, k in enumerate(KEYS):
        ref = views(read(HOME, k))
        orig = views(read(HOME / "review", k))
        for i, row in enumerate(report[k]):
            before, after = [
                views(read(OUT, f"{k}-{i}-{method}")) for method in ("studio", "line")
            ]
            row["scores"] = [
                measure(a, b, c) for a, b, c in zip(ref, before, after, strict=True)
            ]
            delta = np.array(
                [np.subtract(v["anchored"], v["original"])[:2] for v in row["scores"]]
            )
            print(k, i, delta.mean(0), delta.max(0))
            if i:
                continue
            for j, frames in enumerate([ref, orig, before, after]):
                pic = Image.fromarray(frames[1])
                pic = pic.crop(pic.getchannel("A").getbbox())
                pic.thumbnail((204, 304), Image.Resampling.LANCZOS)
                board.paste(
                    pic,
                    (105 + 210 * j - pic.width // 2, 206 + 314 * n - pic.height // 2),
                    pic,
                )
    board.save(OUT / "phone.png")
    (ROOT / "docs/experimentos/palette-control.json").write_text(
        json.dumps(report, indent=2) + "\n"
    )


if __name__ == "__main__":
    prepare()
    audit()
