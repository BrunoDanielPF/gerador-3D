"""Isolate profile-driven geometry with identical textures across all three LODs."""

import sys
import json
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_eye_band import (
    HOME,
    ROOT,
    OUT as BASE,
    PRIOR,
    load_paint_mesh,
    parallel_cameras,
    views,
    read,
    godot,
    input_brightness,
)
from scripts.beta_eye_angles import ANNOTATIONS, ANGLES, scores, align
from private_studio.eye_depth import export, fit

OUT = HOME.parent / "eye-depth"
MODES = ["band", "shift", "curve", "adaptive"]


def prepare():
    src = OUT / "source"
    src.mkdir(exist_ok=True, parents=True)
    items = []
    plans = json.loads((PRIOR / "plans.json").read_text())
    result = {}
    for tag0, row in plans.items():
        if not tag0.endswith("-0") or not row.get("modified"):
            continue
        key = tag0[:-2]
        job = HOME / "jobs" / key
        mesh = load_paint_mesh(job / "model.glb")
        plan = fit(mesh, parallel_cameras(mesh, job), plans[key + "-0"]["region"])
        result[key] = dict(plan=plan)
        if not plan:
            continue
        for mode in MODES[1:]:
            group = []
            for i in range(3):
                tag = f"{key}-{i}-"
                try:
                    export(
                        BASE / "source" / (tag + "band.glb"),
                        src / (tag + mode + ".glb"),
                        plan,
                        "adaptive" if mode == "adaptive" else mode == "curve",
                    )
                except ValueError as e:
                    result[key][mode] = str(e)
                    print(key, i, mode, e, flush=True)
                    break
                group.append(dict(id=tag + mode, unlit=True))
            else:
                result[key][mode] = "render"
                items.extend(group)
    (OUT / "plans.json").write_text(json.dumps(result))
    (OUT / "sources.json").write_text(json.dumps(items))
    if items:
        godot(OUT, "render_beta.gd", [], False)


def compare(angle):
    from PIL import Image, ImageDraw, ImageFont

    panel = Image.new("RGB", (1100, 716), "white")
    draw = ImageDraw.Draw(panel)
    draw.rectangle((0, 0, 1100, 54), fill="#142f41")
    for x, label in enumerate(
        ["Referência", "Faixa ocular", "Profundidade", "Curvatura", "Adaptativa"]
    ):
        draw.text(
            (110 + x * 220, 27),
            label,
            fill="white",
            anchor="mm",
            font=ImageFont.truetype("arial.ttf", 23),
        )
    for i, (name, boxes) in enumerate(ANNOTATIONS.items()):
        key = "kaykit__" + name
        cx, cy, h = boxes[ANGLES.index(angle)]
        ref = input_brightness(views(read(HOME, key))[angle])
        if not all(
            (OUT / "renders" / f"{key}-0-{name}.png").exists() for name in MODES[1:]
        ):
            continue
        frames = [ref] + [
            align(
                ref,
                views(read(BASE if mode == "band" else OUT, f"{key}-0-{mode}"))[angle],
            )
            for mode in MODES
        ]
        for j, frame in enumerate(frames):
            im = (
                Image.fromarray(frame)
                .crop((cx - 4 * h, cy - 3 * h, cx + 4 * h, cy + 3 * h))
                .resize((216, 162), Image.Resampling.LANCZOS)
            )
            panel.paste(im, (2 + 220 * j, 56 + 165 * i), im)
    panel.save(OUT / f"comparison-{angle}.png")


def audit():
    result = json.loads((OUT / "plans.json").read_text())
    for key, row in result.items():
        refs = [input_brightness(v) for v in views(read(HOME, key))]
        boxes = dict(zip(ANGLES, ANNOTATIONS[key.split("__")[1]], strict=True))
        for mode in MODES:
            if mode != "band" and row.get(mode) != "render":
                continue
            row[mode] = []
            for i in range(3):
                images = views(
                    read(BASE if mode == "band" else OUT, f"{key}-{i}-{mode}")
                )
                checks = []
                for j, (target, frame) in enumerate(zip(refs, images, strict=True)):
                    a, b = (x[:, :, 3] > 180 for x in (target, frame))
                    score = dict(
                        silhouette=round(float((a & b).sum() / (a | b).sum()), 6),
                        rgb=round(
                            float(
                                np.abs(
                                    target[a & b, :3].astype("f") - frame[a & b, :3]
                                ).mean()
                            ),
                            5,
                        ),
                    )
                    if j in boxes:
                        score["eye"] = scores(target, align(target, frame), boxes[j])
                    checks.append(score)
                row[mode].append(checks)
    (ROOT / "docs/experimentos/profile-eyes.json").write_text(
        json.dumps(result, indent=2) + "\n"
    )


if __name__ == "__main__":
    if "--audit" not in sys.argv:
        prepare()
    audit()
    for angle in ANGLES:
        compare(angle)
