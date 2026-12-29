"""Apply only the frontal strip to the existing exports of the first 18 humans."""

import sys
import json
import shutil
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_mark_owner import (
    HOME,
    ROOT,
    read,
    views,
    godot,
    update,
    load_paint_mesh,
    parallel_cameras,
    repair,
    measure,
)
from scripts.beta_manifest import MANIFEST

GUARD = "--guard" in sys.argv
TINY = "--tiny" in sys.argv or GUARD
RUN = "face-guard" if GUARD else "face-tiny" if TINY else "face-strip"
OUT = HOME.parent / RUN


def prepare():
    source = OUT / "source"
    source.mkdir(exist_ok=True, parents=True)
    samples = []
    report = {}
    for case in json.loads(MANIFEST.read_text())["cases"]:
        key = case["id"]
        if (
            case["category"] != "humanos"
            or key in ["kaykit__Mage", "kaykit__Rogue"]
            or not (HOME / "jobs" / key / "review.json").exists()
        ):
            continue
        job = HOME / "jobs" / key
        report[key] = []
        for i, stem in enumerate(["model", "model-lod1", "model-lod2"]):
            name = stem + ".glb"
            mesh = load_paint_mesh(job / name)
            old = mesh.visual.material.baseColorTexture.convert("RGB")
            new, marks = repair(
                mesh,
                parallel_cameras(mesh, job),
                old,
                paired=True,
                bridge=True,
                tiny=TINY,
                guard=GUARD,
            )
            if not marks:
                break
            stage = OUT / key
            stage.mkdir(exist_ok=True)
            update(job, stage, name, np.asarray(old), new)
            report[key].append(dict(strip=marks))
            for label, folder in [("before", job), ("after", stage)]:
                tag = f"{key}-{i}-{label}"
                shutil.copyfile(folder / name, source / (tag + ".glb"))
                samples.append(dict(id=tag, unlit=True))
        print(key, len(report[key]), flush=True)
    if len(report) != 18:
        raise ValueError("Expected frozen cohort")
    (OUT / "plan.json").write_text(json.dumps(report))
    (OUT / "sources.json").write_text(json.dumps(samples))
    godot(OUT, "render_beta.gd", [], False)


def audit():
    report = json.loads((OUT / "plan.json").read_text())
    keys = [k for k in report if report[k]]
    panel = Image.new("RGB", (750, 48 + 240 * len(keys)), "white")
    draw = ImageDraw.Draw(panel)
    draw.rectangle((0, 0, 750, 48), fill="#173449")
    for j, title in enumerate(["Referência", "Exportado", "Faixa frontal"]):
        draw.text(
            (125 + 250 * j, 24),
            title,
            anchor="mm",
            fill="white",
            font=ImageFont.truetype("arial.ttf", 21),
        )
    for n, k in enumerate(keys):
        ref = views(read(HOME, k))
        for i, level in enumerate(report[k]):
            before, after = [
                views(read(OUT, f"{k}-{i}-{label}")) for label in ["before", "after"]
            ]
            rows = [
                measure(a, b, c) for a, b, c in zip(ref, before, after, strict=True)
            ]
            level["views"] = rows
            delta = np.array(
                [np.subtract(r["anchored"], r["original"])[:2] for r in rows]
            )
            print(k, i, delta.mean(0), delta.max(0))
            if i:
                continue
            for j, frame in enumerate([ref, before, after]):
                im = Image.fromarray(frame[0])
                x, y, w, h = im.getchannel("A").getbbox()
                size = int((h - y) * 0.46)
                mid = (x + w) // 2
                im = im.crop((mid - size // 2, y, mid + size // 2, y + size))
                im.thumbnail((234, 234), Image.Resampling.LANCZOS)
                panel.paste(
                    im,
                    (125 + 250 * j - im.width // 2, 168 + 240 * n - im.height // 2),
                    im,
                )
    panel.save(OUT / "phone.png")
    (ROOT / "docs/experimentos" / (RUN + ".json")).write_text(
        json.dumps(report, indent=2) + "\n"
    )


if __name__ == "__main__":
    prepare()
    audit()
