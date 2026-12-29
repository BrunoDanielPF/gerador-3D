"""Measure front vs diagonal ownership of facial paint across eight cameras."""

from pathlib import Path
import sys
import json
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_orbit_fit import (
    HOME,
    ROOT,
    KEYS,
    TRIAL,
    views,
    read,
    godot,
    load_paint_mesh,
    image_and_buffer,
)
from scripts.beta_recess import update, measure
from private_studio.eye_owner import locate, repair

OUT = TRIAL / "owner"
MODES = ["front", "diagonal", "wide"]


def prepare():
    items = []
    src = OUT / "source"
    src.mkdir(exist_ok=True, parents=True)
    report = {}
    for k in KEYS:
        frames = views(read(HOME, k))
        eyes = locate(frames)
        report[k] = {}
        if not eyes:
            continue
        job = HOME / "jobs" / k
        path = job / "model.glb"
        mesh = load_paint_mesh(path)
        old = image_and_buffer(path)[0]
        for mode in MODES:
            result, count = repair(mesh, Image.fromarray(old), frames, eyes, mode)
            stage = OUT / k / mode
            stage.mkdir(exist_ok=True, parents=True)
            update(job, stage, path.name, old, result)
            tag = k + "-" + mode
            (src / (tag + ".glb")).write_bytes((stage / path.name).read_bytes())
            items.append(dict(id=tag, unlit=True))
            report[k][mode] = dict(texels=count)
        print(k, flush=True)
    (OUT / "report.json").write_text(json.dumps(report))
    (OUT / "sources.json").write_text(json.dumps(items))
    godot(OUT, "render_beta.gd", [], False)


def audit():
    report = json.loads((OUT / "report.json").read_text())
    board = Image.new(
        "RGB", (1050, 48 + 210 * sum(bool(v) for v in report.values())), "white"
    )
    d = ImageDraw.Draw(board)
    d.rectangle((0, 0, 1050, 48), fill="#173449")
    for i, t in enumerate(
        ["Referência", "Original", "Frontal", "Diagonal", "Ampliada"]
    ):
        d.text(
            (105 + i * 210, 24),
            t,
            anchor="mm",
            fill="white",
            font=ImageFont.truetype("arial.ttf", 21),
        )
    n = 0
    for k, r in report.items():
        if not r:
            continue
        ref, base = views(read(HOME, k)), views(read(HOME / "review", k))
        eyes = locate(ref)
        frames = [ref, base]
        for mode in MODES:
            f = views(read(OUT, k + "-" + mode))
            frames.append(f)
            r[mode]["views"] = [
                measure(a, b, c) for a, b, c in zip(ref, base, f, strict=True)
            ]
            regional = []
            for view, center, wh, x, w in eyes:
                for i, p, size in [(view, center, wh), (0, x, w)]:
                    left, t = np.maximum(0, (p - size * 0.76).astype(int))
                    h, b = np.minimum(768, (p + size * 0.76).astype(int))
                    regional.append(
                        measure(
                            ref[i][t:b, left:h], base[i][t:b, left:h], f[i][t:b, left:h]
                        )
                    )
            r[mode]["region"] = regional
            print(
                k,
                mode,
                np.mean(
                    [[v[m][:2] for m in ("original", "anchored")] for v in regional], 0
                ).round(4),
            )
        x, y = eyes[1][1].astype(int)
        half = int(max(eyes[1][2]) * 0.98)
        for i, f in enumerate(frames):
            pic = Image.fromarray(
                f[1][y - half : y + half, x - half : x + half]
            ).resize((206, 206), Image.Resampling.LANCZOS)
            board.paste(pic, (2 + 210 * i, 50 + 210 * n), pic)
        n += 1
    board.save(OUT / "phone.png")
    (ROOT / "docs/experimentos/eye-owner.json").write_text(
        json.dumps(report, indent=2) + "\n"
    )


if __name__ == "__main__":
    prepare()
    audit()
