"""Evaluate surface donors against the unchanged projection and in Godot."""

from pathlib import Path
import sys
import time
import json
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_detail_guard import (
    OUT as DETAIL,
    KEYS as CARS,
    HOME,
    ROOT,
    read,
    tile,
    godot,
    update,
    image_and_buffer,
    variants,
)
from scripts.beta_edge_audit import measure
from private_studio.silhouette import bake, atlas_mask
from private_studio.hidden_color import fill, consensus
from app.local_paint import recorded_paint_masks
from app.asset_attributes import load_paint_mesh
from scripts.beta_manifest import sha

OUT = HOME.parent / "hidden-color"
KEYS = CARS + [
    "cutemonsters__Ghost",
    "cutemonsters__Cyclops",
    "cutemonsters__Bat",
    "cutemonsters__Mushroom",
    "animatedmen__Male_Casual",
    "animatedwomen__Female_Dress",
    "farmanimal__Cow",
    "farmanimal__Zebra",
]


def prepare(angular=False):
    folder = OUT / "angular" if angular else OUT
    items = []
    src = folder / "source"
    src.mkdir(exist_ok=True, parents=True)
    for k in KEYS:
        job = HOME / "jobs" / k
        if sha(job / "model.glb") != sha(HOME / "review/source" / (k + ".glb")):
            raise ValueError("Changed control")
        mesh = load_paint_mesh(job / "model.glb")
        old = image_and_buffer(job / "model.glb")[0]
        for name in ["angular"] if angular else ["nearest", "uniform"]:
            if name == "nearest" and k in CARS:
                continue
            path = folder / k / name
            path.mkdir(exist_ok=True, parents=True)
            start = time.monotonic()
            evidence = {}

            def vote(*args):
                color, evidence["changed"] = consensus(*args)
                return color

            result, _ = bake(
                mesh,
                job,
                completion={"angular": vote, "uniform": fill}.get(name),
                evidence=evidence if angular else None,
            )
            image = result.visual.material.baseColorTexture
            if k in CARS:
                with Image.open(job / "diagnostics/model-conflicts.png") as im:
                    diagnostic = np.asarray(im.convert("RGB"))
                    guard = variants(old, np.asarray(image), diagnostic)[0]["detail"]
                    image = guard if not angular else image
                if angular:
                    protect = recorded_paint_masks(diagnostic)[2]
                    override = atlas_mask(
                        evidence["surface"], evidence["margin"], evidence["changed"]
                    )
                    image = Image.fromarray(
                        np.where(
                            (override & ~protect)[:, :, None],
                            np.asarray(image),
                            np.asarray(guard),
                        )
                    )
            update(job, path, "model.glb", old, image)
            tag = k + "-" + name
            (src / (tag + ".glb")).write_bytes((path / "model.glb").read_bytes())
            items.append(dict(id=tag, unlit=True))
            print(k, name, round(time.monotonic() - start, 2), flush=True)
    (folder / "sources.json").write_text(json.dumps(items))
    godot(folder, "render_beta.gd", [], False)


def images(k, angular=False):
    return [
        read(HOME, k),
        read(HOME / "review", k),
        read(DETAIL, k + "-0-detail") if k in CARS else read(OUT, k + "-nearest"),
        read(OUT / "angular", k + "-angular") if angular else read(OUT, k + "-uniform"),
    ]


def audit(angular=False):
    folder = OUT / "angular" if angular else OUT
    rows = {}
    board = Image.new("RGB", (800, 44 + 175 * len(KEYS)), "white")
    d = ImageDraw.Draw(board)
    d.rectangle((0, 0, 800, 44), fill="#173449")
    for j, title in enumerate(
        ["Entrada", "Original", "Anterior", "Consenso" if angular else "Superfície"]
    ):
        d.text(
            (100 + 200 * j, 22),
            title,
            font=ImageFont.truetype("arial.ttf", 18),
            anchor="mm",
            fill="white",
        )
    for i, k in enumerate(KEYS):
        ref, orig, base, new = images(k, angular)
        if not np.array_equal(orig[:, :, 3], new[:, :, 3]):
            raise ValueError("Changed original silhouette")
        rows[k] = [measure(tile(ref, j), tile(base, j), tile(new, j)) for j in range(8)]
        for j, frame in enumerate([ref, orig, base, new]):
            pic = Image.fromarray(tile(frame, 5 if k in CARS else 1))
            pic = pic.crop(pic.getchannel("A").getbbox())
            pic.thumbnail((192, 168), Image.Resampling.LANCZOS)
            board.paste(
                pic,
                (100 + j * 200 - pic.width // 2, 132 + i * 175 - pic.height // 2),
                pic,
            )
        delta = np.array([np.subtract(r["anchored"], r["original"]) for r in rows[k]])
        print(k, delta.mean(0)[:2].round(5), delta.sum(0)[3:])
    board.save(folder / "phone.png")
    (
        ROOT
        / "docs/experimentos"
        / ("angular.json" if angular else "hidden-color.json")
    ).write_text(json.dumps(rows, indent=2) + "\n")


if __name__ == "__main__":
    for angular in [False, True]:
        prepare(angular)
        audit(angular)
