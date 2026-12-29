"""Evaluate common scale and wheel-safe fitting across the three exported levels."""

import sys
import json
import shutil
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_aspect_fit import (
    HOME,
    ROOT,
    views,
    read,
    input_brightness,
    scores,
    godot,
    repaint,
)
from scripts.beta_motion_repaint import KEYS as CARS
from private_studio.aspect_fit import static_copy
from private_studio.chassis_fit import export as wheel_copy
from private_studio.paint_package import image_and_buffer, update
from app.model_job_state import read_verified_export
from PIL import Image

OUT = HOME.parent / "aspect-levels"
KEYS = [
    *CARS,
    "animatedfish__Whale",
    "animatedmech__Mike",
    "rpg__Book",
    "kaykit__Barbarian",
]
STEMS = ["model", "model-lod1", "model-lod2"]


def prepare():
    items = []
    plans = {}
    src = OUT / "source"
    src.mkdir(exist_ok=True, parents=True)
    for key in KEYS:
        job = HOME / "jobs" / key
        meta = read_verified_export(job)
        if bool(meta.get("motion", {}).get("accepted")) != (key in CARS):
            raise ValueError(key)
        stage = OUT / key / "geometry"
        final = OUT / key / "paint"
        for folder in [stage, final]:
            folder.mkdir(exist_ok=True, parents=True)
        plan = None
        for i, stem in enumerate(STEMS):
            name = stem + ".glb"
            if key in CARS:
                clip = f"motion-{i}.glb"
                plan = wheel_copy(job / clip, stage / clip, plan, job)
                static_copy(job / name, stage / name, job, chassis=plan)
            else:
                plan = static_copy(job / name, stage / name, job, scale=plan)
            repaint(stage / name, final / name, job)
            if key in CARS:
                old = image_and_buffer(stage / name)[0]
                new = image_and_buffer(final / name)[0]
                update(stage, final, clip, old, Image.fromarray(new))
            for label, folder in [("initial", job), ("updated", final)]:
                tag = f"{key}-{i}-{label}"
                shutil.copyfile(folder / name, src / (tag + ".glb"))
                items.append(dict(id=tag, unlit=True))
            print(key, i, flush=True)
        plans[key] = plan
        (OUT / "plans.json").write_text(json.dumps(plans))
    (OUT / "sources.json").write_text(json.dumps(items))
    godot(OUT, "render_beta.gd", [], False)


def audit():
    result = json.loads((OUT / "plans.json").read_text())
    for key in KEYS:
        ref = [input_brightness(v) for v in views(read(HOME, key))]
        levels = []
        for i in range(3):
            before, after = [
                views(read(OUT, f"{key}-{i}-{label}"))
                for label in ["initial", "updated"]
            ]
            levels.append(
                [scores(a, b, c) for a, b, c in zip(ref, before, after, strict=True)]
            )
        result[key] = dict(plan=result[key], levels=levels)
    (ROOT / "docs/experimentos/aspect-levels.json").write_text(
        json.dumps(result, indent=2) + "\n"
    )


if __name__ == "__main__":
    prepare()
    audit()
