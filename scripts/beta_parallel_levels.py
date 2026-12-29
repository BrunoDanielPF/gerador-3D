"""Cross-check orthographic review against three Godot levels per object."""

import json
import sys
import shutil
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_eight_projection import (
    HOME,
    ROOT,
    read,
    views,
    godot,
    measure,
    update,
)
from private_studio.diagonal_fill import parallel_cameras, project
from app.asset_attributes import load_paint_mesh
from app.regional_projection import assess
from private_studio.detail_guard import trial

OUT = HOME.parent / "parallel-levels"
KEYS = ["survival__Radio", "animatedfish__Shark", "easyenemy__Frog"]


def prepare():
    source = OUT / "source"
    source.mkdir(parents=True, exist_ok=True)
    samples = []
    report = {}
    for key in KEYS:
        original = HOME / "jobs" / key
        stage = OUT / key
        stage.mkdir(exist_ok=True)
        report[key] = []
        for i, stem in enumerate(["model", "model-lod1", "model-lod2"]):
            name = stem + ".glb"
            mesh = load_paint_mesh(original / name)
            old = mesh.visual.material.baseColorTexture.convert("RGB")
            fitted = parallel_cameras(mesh, original)
            with Image.open(
                original / "diagnostics" / (stem + "-conflicts.png")
            ) as image:
                variants, stats = project(
                    mesh, fitted, np.asarray(image.convert("RGB")), spread=True
                )
            new = variants["spread"]
            scores = assess(
                mesh,
                {k: np.asarray(im) for k, (im, _, _) in fitted.items()},
                dict(original=old, detail=new),
                {},
                {},
                cameras={k: (None, m) for k, (_, _, m) in fitted.items()},
            )
            review = dict(
                coverage=stats,
                internal={k: t.tolist() for k, t in scores.items()},
                internal_pass=trial(scores),
            )
            report[key].append(review)
            update(original, stage, name, np.asarray(old), new)
            for label, folder in [("original", original), ("parallel", stage)]:
                tag = f"{key}-{i}-{label}"
                shutil.copyfile(folder / name, source / (tag + ".glb"))
                samples.append(dict(id=tag, unlit=True))
            print(key, i, review["internal_pass"], flush=True)
    (OUT / "sources.json").write_text(json.dumps(samples))
    (OUT / "plan.json").write_text(json.dumps(report))
    godot(OUT, "render_beta.gd", [], False)


def audit():
    report = json.loads((OUT / "plan.json").read_text())
    panel = Image.new("RGB", (720, 48 + 8 * 148), "white")
    draw = ImageDraw.Draw(panel)
    draw.rectangle((0, 0, 720, 48), fill="#173449")
    for j, title in enumerate(["Referência", "Exportado", "Paralela + difusão"]):
        draw.text(
            (120 + 240 * j, 24),
            title,
            font=ImageFont.truetype("arial.ttf", 21),
            anchor="mm",
            fill="white",
        )
    for key, levels in report.items():
        ref = views(read(HOME, key))
        for i, level in enumerate(levels):
            before, after = [
                views(read(OUT, f"{key}-{i}-{label}"))
                for label in ("original", "parallel")
            ]
            rows = [
                measure(a, b, c) for a, b, c in zip(ref, before, after, strict=True)
            ]
            if key == "easyenemy__Frog" and i == 0:
                for j, frames in enumerate((ref, before, after)):
                    for v, frame in enumerate(frames):
                        pic = Image.fromarray(frame)
                        pic = pic.crop(pic.getchannel("A").getbbox())
                        pic.thumbnail((228, 138), Image.Resampling.LANCZOS)
                        panel.paste(
                            pic,
                            (
                                120 + j * 240 - pic.width // 2,
                                122 + v * 148 - pic.height // 2,
                            ),
                            pic,
                        )
                panel.save(OUT / "frog.png")
            scores = {
                k: [r[kind][:2] for r in rows]
                for k, kind in [("original", "original"), ("detail", "anchored")]
            }
            delta = np.subtract(scores["detail"], scores["original"])
            level.update(
                godot=rows,
                godot_pass=bool(
                    delta.shape == (8, 2)
                    and np.isfinite(delta).all()
                    and (delta <= 0).all()
                    and delta[:, 0].mean() < -1
                ),
            )
            print(
                key,
                i,
                level["godot_pass"],
                np.mean(scores["original"], 0)[:2],
                np.mean(scores["detail"], 0)[:2],
            )
    (ROOT / "docs/experimentos/parallel-levels.json").write_text(
        json.dumps(report, indent=2) + "\n"
    )


if __name__ == "__main__":
    prepare()
    audit()
