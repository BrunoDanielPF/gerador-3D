"""Test shade recovery against the first 66 recorded controls, at three LODs."""

import json
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_eye_sheet import (
    ROOT,
    HOME,
    godot,
    image_and_buffer,
    update,
    read,
    views,
    measure,
)
from app.local_paint import recorded_paint_masks
from private_studio.palette_line import clean, estimate

OUT = HOME.parent / "palette-line"


def prepare():
    docs = ROOT / "docs/experimentos"
    cohort = set(json.loads((docs / "eye-sheet.json").read_text()))
    for batch in ["beta-63-64", "beta-65-66"]:
        cohort.update(json.loads((docs / (batch + ".json")).read_text()))
    if len(cohort) != 66:
        raise ValueError("Cohort mismatch")
    src = OUT / "source"
    src.mkdir(parents=True, exist_ok=True)
    items = []
    report = {}
    for k in sorted(cohort):
        job = HOME / "jobs" / k
        mid = estimate(job)
        if mid is None:
            report[k] = None
            continue
        stage = OUT / k
        stage.mkdir(exist_ok=True)
        entry = report[k] = dict(color=mid.tolist(), levels=[])
        for i, name in enumerate(["model.glb", "model-lod1.glb", "model-lod2.glb"]):
            old = image_and_buffer(job / name)[0]
            with Image.open(
                job / "diagnostics" / (Path(name).stem + "-conflicts.png")
            ) as im:
                seen, missing, protected = recorded_paint_masks(
                    np.asarray(im.convert("RGB"))
                )
            fixed, count = clean(old, mid, missing & ~seen & ~protected)
            update(job, stage, name, old, Image.fromarray(fixed))
            entry["levels"].append(dict(changed=count))
            for folder, method in [(job, "original"), (stage, "fixed")]:
                tag = f"{k}-{i}-{method}"
                (src / (tag + ".glb")).write_bytes((folder / name).read_bytes())
                items.append(dict(id=tag, unlit=True))
        print(k, flush=True)
    (OUT / "sources.json").write_text(json.dumps(items))
    (OUT / "plan.json").write_text(json.dumps(report))
    godot(OUT, "render_beta.gd", [], False)


def audit():
    report = json.loads((OUT / "plan.json").read_text())
    keys = [k for k in report if report[k]]
    board = Image.new("RGB", (720, 48 + 220 * len(keys)), "white")
    draw = ImageDraw.Draw(board)
    draw.rectangle((0, 0, 720, 48), fill="#173449")
    for j, name in enumerate(["Referência", "Original", "Paleta"]):
        draw.text(
            (120 + 240 * j, 24),
            name,
            anchor="mm",
            font=ImageFont.truetype("arial.ttf", 22),
            fill="white",
        )
    for n, k in enumerate(keys):
        ref = views(read(HOME, k))
        for i, r in enumerate(report[k]["levels"]):
            before, after = [
                views(read(OUT, f"{k}-{i}-{method}"))
                for method in ("original", "fixed")
            ]
            r["scores"] = [
                measure(a, b, c) for a, b, c in zip(ref, before, after, strict=True)
            ]
            diff = np.array(
                [np.subtract(v["anchored"], v["original"])[:2] for v in r["scores"]]
            )
            r["passed"] = bool(
                (diff.max(0) <= [0.05, 0.006]).all()
                and (diff.mean(0) <= [0, 0.001]).all()
                and diff.mean(0)[0] < -0.001
            )
            if i:
                continue
            for j, frame in enumerate((ref, before, after)):
                pic = Image.fromarray(frame[1])
                pic = pic.crop(pic.getchannel("A").getbbox())
                pic.thumbnail((230, 212), Image.Resampling.LANCZOS)
                board.paste(
                    pic,
                    (120 + 240 * j - pic.width // 2, 158 + 220 * n - pic.height // 2),
                    pic,
                )
        report[k]["passed"] = all(r["passed"] for r in report[k]["levels"])
        print(k, report[k]["passed"], flush=True)
    board.save(OUT / "phone.png")
    (ROOT / "docs/experimentos/palette-line.json").write_text(
        json.dumps(report, indent=2) + "\n"
    )


if __name__ == "__main__":
    prepare()
    audit()
