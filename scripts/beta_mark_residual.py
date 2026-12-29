"""Audit local inverse paint in Godot, keeping reference renders out of the solver."""

import sys
import json
import shutil
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_aspect_levels import (
    HOME,
    ROOT,
    OUT as PRIOR,
    KEYS,
    STEMS,
    views,
    read,
    input_brightness,
    godot,
    update,
)
from private_studio.diagonal_fill import parallel_cameras
from private_studio.mark_residual import variants, frontal
from app.asset_attributes import load_paint_mesh
from scripts.beta_edge_audit import measure

FACES = "--faces" in sys.argv
OUT = HOME.parent / ("residual-faces" if FACES else "residual-v1")
REPORT = "mark-residual-faces.json" if FACES else "mark-residual.json"


FRONT = "--front" in sys.argv
if FRONT:
    OUT = HOME.parent / "residual-front"
    REPORT = "mark-residual-front.json"


COMBINED = "--combined" in sys.argv
if "--wide" in sys.argv or COMBINED:
    from functools import partial

    frontal = partial(frontal, wide=True)
    FRONT = True
    OUT = HOME.parent / "residual-wide"
    REPORT = "mark-residual-wide.json"


if COMBINED:
    OUT = HOME.parent / "residual-combined"
    REPORT = "mark-residual-combined.json"


def face_inputs():
    from scripts.beta_parallel_levels import KEYS as levels

    if COMBINED:
        for key in [
            "cutemonsters__Bat",
            "cutemonsters__Skull",
            "cutemonsters__Cyclops",
            "kaykit__Barbarian",
        ]:
            yield key, HOME / "jobs" / key, STEMS
        return
    if FRONT:
        yield "kaykit__Barbarian", PRIOR / "kaykit__Barbarian" / "paint", STEMS
    for key in levels:
        yield key, HOME.parent / "parallel-levels" / key, STEMS
    for key in [
        "cutemonsters__Bat",
        "cutemonsters__Skull",
        "cutemonsters__Cyclops",
        "rpgcharacters__Warrior",
        "animateddinosaurs__Velociraptor",
    ]:
        job = HOME / "jobs" / key
        yield key, job, STEMS[:1]


def prepare():
    src = OUT / "source"
    src.mkdir(exist_ok=True, parents=True)
    items = []
    stats = {}
    inputs = (
        face_inputs()
        if FACES or FRONT
        else ((key, PRIOR / key / "paint", STEMS) for key in KEYS)
    )
    for key, base, stems in inputs:
        for i, stem in enumerate(stems):
            name = stem + ".glb"
            mesh = load_paint_mesh(base / name)
            old = np.asarray(mesh.visual.material.baseColorTexture.convert("RGB"))
            if COMBINED:
                from private_studio.paint import proposals

                stats_fill, colors = proposals(base, stem)
                if stats_fill:
                    mesh.visual.material.baseColorTexture = colors["anchored"]
            modes, changes = (frontal if FRONT else variants)(
                mesh, parallel_cameras(mesh, HOME / "jobs" / key)
            )
            if COMBINED and stats_fill:
                modes["fill"] = colors["anchored"]
                changes["fill"] = {}
            tag = f"{key}-{i}"
            print(tag, len(modes), flush=True)
            stats[tag] = changes
            if modes:
                shutil.copyfile(base / name, src / (tag + "-base.glb"))
                items.append(dict(id=tag + "-base", unlit=True))
            for mode, image in modes.items():
                stage = OUT / mode
                stage.mkdir(exist_ok=True)
                update(base, stage, name, old, image)
                shutil.copyfile(stage / name, src / (tag + "-" + mode + ".glb"))
                items.append(dict(id=tag + "-" + mode, unlit=True))
    (OUT / "sources.json").write_text(json.dumps(items))
    (OUT / "marks.json").write_text(json.dumps(stats))
    godot(OUT, "render_beta.gd", [], False)


def audit():
    stats = json.loads((OUT / "marks.json").read_text())
    results = {}
    for tag, modes in stats.items():
        key = tag.rsplit("-", 1)[0]
        results[tag] = {}
        if not modes:
            continue
        ref = [input_brightness(im) for im in views(read(HOME, key))]
        base = views(read(OUT, tag + "-base"))
        for mode, marks in modes.items():
            images = views(read(OUT, tag + "-" + mode))
            scores = [measure(*row) for row in zip(ref, base, images, strict=True)]
            delta = np.array([s["anchored"] for s in scores]) - np.array(
                [s["original"] for s in scores]
            )
            results[tag][mode] = dict(delta=delta[:, :2].round(6).tolist(), marks=marks)
            if COMBINED:
                results[tag][mode]["baseline"] = [s["original"][:2] for s in scores]
            print(tag, mode, delta.mean(0)[:2], (delta[:, :2] > 0).sum(0), flush=True)
    (ROOT / "docs/experimentos" / REPORT).write_text(
        json.dumps(results, indent=2) + "\n"
    )


def comparison(angle):
    from PIL import Image, ImageDraw, ImageFont

    panel = Image.new("RGB", (900, 950), "white")
    draw = ImageDraw.Draw(panel)
    draw.rectangle((0, 0, 900, 48), fill="#152c39")
    for x, label in enumerate(["Referência", "Original", "Ajuste conjunto"]):
        draw.text(
            (150 + x * 300, 24),
            label,
            anchor="mm",
            fill="white",
            font=ImageFont.truetype("arial.ttf", 23),
        )
    for y, key in enumerate(
        [
            "cutemonsters__Cyclops",
            "cutemonsters__Bat",
            "cutemonsters__Skull",
            "kaykit__Barbarian",
        ]
    ):
        frames = [input_brightness(views(read(HOME, key))[angle])]
        frames.extend(
            views(read(OUT, key + "-0-" + mode))[angle] for mode in ["base", "front"]
        )
        for x, frame in enumerate(frames):
            image = Image.fromarray(frame)
            image = image.crop(image.getchannel("A").getbbox())
            image.thumbnail((294, 213), Image.Resampling.LANCZOS)
            panel.paste(
                image,
                (150 + x * 300 - image.width // 2, 160 + y * 225 - image.height // 2),
                image,
            )
    panel.save(OUT / f"comparison-{angle}.png")


if __name__ == "__main__":
    if "--audit" not in sys.argv:
        prepare()
    audit()
    if COMBINED:
        for angle in (0, 1, 2, 7):
            comparison(angle)
