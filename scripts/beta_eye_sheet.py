"""Use only the job's extracted sheet for generation. Audit against withheld renders."""

from pathlib import Path
import sys
import json
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_eye_owner import (
    HOME,
    ROOT,
    TRIAL,
    load_paint_mesh,
    image_and_buffer,
    views,
    read,
    godot,
    update,
    repair,
    locate,
    measure,
)
from private_studio.eye_owner import registered

OUT = TRIAL / "sheet"
MODES = ["wide", "blend", "mapped"]


def prepare():
    cohort = list(
        json.loads((ROOT / "docs/experimentos/recess-lod.json").read_text())
    ) + [
        "cutemonsters__Tree",
        "rpgcharacters__Warrior",
        "animateddinosaurs__Velociraptor",
    ]
    src = OUT / "source"
    src.mkdir(exist_ok=True, parents=True)
    report = {}
    items = []
    for k in cohort:
        job = HOME / "jobs" / k
        report[k] = []
        for i, name in enumerate(["model.glb", "model-lod1.glb", "model-lod2.glb"]):
            path = job / name
            mesh = load_paint_mesh(path)
            frames = registered(mesh, job)
            eyes = locate(frames)
            if eyes is None:
                report[k].append(None)
                continue
            record = {}
            report[k].append(record)
            old = image_and_buffer(path)[0]
            for mode in ["base", *MODES]:
                source = path
                if mode != "base":
                    im, n = repair(mesh, Image.fromarray(old), frames, eyes, mode)
                    stage = OUT / k / mode
                    stage.mkdir(exist_ok=True, parents=True)
                    update(job, stage, name, old, im)
                    source = stage / name
                    record[mode] = dict(texels=n)
                tag = f"{k}-{i}-{mode}"
                (src / (tag + ".glb")).write_bytes(source.read_bytes())
                items.append(dict(id=tag, unlit=True))
        if any(report[k]):
            print(k, flush=True)
    (OUT / "sources.json").write_text(json.dumps(items))
    (OUT / "plan.json").write_text(json.dumps(report))
    godot(OUT, "render_beta.gd", [], False)


def audit():
    report = json.loads((OUT / "plan.json").read_text())
    hits = [k for k, v in report.items() if v[0]]
    board = Image.new("RGB", (1050, 48 + 410 * len(hits)), "white")
    d = ImageDraw.Draw(board)
    d.rectangle((0, 0, 1050, 48), fill="#173449")
    for j, title in enumerate(
        ["Referência", "Original", "Diagonal", "Combinada", "Coordenadas"]
    ):
        d.text(
            (105 + j * 210, 24),
            title,
            anchor="mm",
            fill="white",
            font=ImageFont.truetype("arial.ttf", 21),
        )
    for k, levels in report.items():
        if not any(levels):
            continue
        ref = views(read(HOME, k))
        for i, r in enumerate(levels):
            if not r:
                continue
            base = views(read(OUT, f"{k}-{i}-base"))
            cols = [ref, base]
            for mode in MODES:
                after = views(read(OUT, f"{k}-{i}-{mode}"))
                cols.append(after)
                scores = [
                    measure(a, b, c) for a, b, c in zip(ref, base, after, strict=True)
                ]
                r[mode]["views"] = scores
                diff = np.array(
                    [np.subtract(s["anchored"], s["original"])[:2] for s in scores]
                )
                r[mode]["mean"] = diff.mean(0).tolist()
                r[mode]["worst"] = diff.max(0).tolist()
                print(k, i, mode, diff.mean(0).round(4), diff.max(0).round(4))
            if i:
                continue
            for col, frames in enumerate(cols):
                for line, view in enumerate([0, 1]):
                    pic = Image.fromarray(frames[view])
                    pic = pic.crop(pic.getchannel("A").getbbox())
                    pic.thumbnail((206, 200), Image.Resampling.LANCZOS)
                    board.paste(
                        pic,
                        (
                            105 + 210 * col - pic.width // 2,
                            150 + 410 * hits.index(k) + 205 * line - pic.height // 2,
                        ),
                        pic,
                    )
    board.save(OUT / "phone.png")
    (ROOT / "docs/experimentos/eye-sheet.json").write_text(
        json.dumps(report, indent=2) + "\n"
    )


if __name__ == "__main__":
    prepare()
    audit()
