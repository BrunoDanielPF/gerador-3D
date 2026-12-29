"""Hold the gap fill and scale fixed while varying the region of facial projection."""

import json
import shutil
import sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_aspect_levels import (
    HOME,
    ROOT,
    STEMS,
    views,
    read,
    input_brightness,
    godot,
    update,
)
from scripts.beta_edge_audit import measure
from private_studio.head_envelope import shoulders, transfer
from private_studio.diagonal_fill import parallel_cameras
from private_studio.mark_residual import frontal, support, dark_features
from private_studio.paint import proposals
from app.asset_attributes import load_paint_mesh

SHARED = "--shared" in sys.argv
LABEL = "shared-face" if SHARED else "bounded-face"
OUT = HOME.parent / LABEL
KEYS = [
    "kaykit__Barbarian",
    "kaykit__Mage",
    "kaykit__Knight",
    "kaykit__Rogue",
    "rpgcharacters__Warrior",
    "rpgcharacters__Ranger",
    "rpgcharacters__Cleric",
    "cutemonsters__Bat",
    "cutemonsters__Skull",
    "cutemonsters__Cyclops",
    "cutemonsters__Yeti",
]


def prepare():
    src = OUT / "source"
    src.mkdir(exist_ok=True, parents=True)
    items = []
    records = {}
    for key in KEYS:
        job = HOME / "jobs" / key
        for i, stem in enumerate(STEMS):
            tag = f"{key}-{i}"
            name = stem + ".glb"
            mesh = load_paint_mesh(job / name)
            old = np.asarray(mesh.visual.material.baseColorTexture.convert("RGB"))
            cameras = parallel_cameras(mesh, job)
            current = np.asarray(cameras["front"][0])
            if not i:
                principal = current
            region = transfer(principal, current) if SHARED else shoulders(current)
            row = records[tag] = dict(region=region)
            print(tag, region, flush=True)
            if region is None:
                continue
            if not (support(current) | dark_features(current)).any():
                continue
            cached = HOME.parent / "residual-combined/source" / (tag + "-fill.glb")
            if SHARED and not cached.exists():
                cached = HOME.parent / "bounded-face/source" / (tag + "-fill.glb")
            if cached.exists():
                fill = load_paint_mesh(cached).visual.material.baseColorTexture.convert(
                    "RGB"
                )
            else:
                stats, colors = proposals(job, stem)
                fill = (
                    colors["anchored"]
                    if stats
                    else mesh.visual.material.baseColorTexture.convert("RGB")
                )
            mesh.visual.material.baseColorTexture = fill
            result, _ = frontal(mesh, cameras, wide=True, restrict=True, plan=region)
            if not result:
                continue
            full, _ = frontal(mesh, cameras, wide=True)
            modes = dict(fill=fill, wide=full["front"], bounded=result["front"])
            row["modified"] = {}
            for label, im in modes.items():
                stage = OUT / label
                stage.mkdir(exist_ok=True)
                update(job, stage, name, old, im)
                shutil.copyfile(stage / name, src / (tag + "-" + label + ".glb"))
                items.append(dict(id=tag + "-" + label, unlit=True))
                row["modified"][label] = int(
                    np.any(np.asarray(im) != np.asarray(fill), axis=2).sum()
                )
            (OUT / "progress.json").write_text(json.dumps(records))
    (OUT / "plans.json").write_text(json.dumps(records))
    (OUT / "sources.json").write_text(json.dumps(items))
    godot(OUT, "render_beta.gd", [], False)


def changed_lower(control, candidate):
    # Fixed bottom 40% independently of the shoulder detector. Ignore rounding noise.
    active = control[:, :, 3] > 180
    y = np.nonzero(active)[0]
    if not y.size or not np.array_equal(control[:, :, 3], candidate[:, :, 3]):
        raise ValueError("Missing or mismatched silhouettes")
    keep = active & (np.arange(len(control))[:, None] >= y.min() + 0.60 * np.ptp(y))
    change = np.abs(control[:, :, :3].astype(np.int16) - candidate[:, :, :3]).max(2) > 3
    return int((change & keep).sum())


def comparison(records, angle):
    from PIL import Image, ImageDraw, ImageFont

    tags = [
        tag
        for tag, row in records.items()
        if tag.endswith("-0") and row.get("modified")
    ]
    if not tags:
        return
    panel = Image.new("RGB", (1000, 56 + 253 * len(tags)), "white")
    draw = ImageDraw.Draw(panel)
    draw.rectangle((0, 0, 1000, 55), fill="#163449")
    for x, title in enumerate(
        ["Referência", "Preenchimento", "Projeção ampla", "Região limitada"]
    ):
        draw.text(
            (125 + x * 250, 27),
            title,
            font=ImageFont.truetype("arial.ttf", 22),
            anchor="mm",
            fill="white",
        )
    for y, tag in enumerate(tags):
        ref = input_brightness(views(read(HOME, tag[:-2]))[angle])
        frames = [ref] + [
            views(read(OUT, tag + "-" + label))[angle]
            for label in ("fill", "wide", "bounded")
        ]
        for x, frame in enumerate(frames):
            im = Image.fromarray(frame)
            im = im.crop(im.getchannel("A").getbbox())
            im.thumbnail((244, 244), Image.Resampling.LANCZOS)
            panel.paste(
                im, (125 + 250 * x - im.width // 2, 182 + 253 * y - im.height // 2), im
            )
    panel.save(OUT / f"comparison-{angle}.png")


def audit():
    records = json.loads((OUT / "plans.json").read_text())
    for tag, row in records.items():
        if not row.get("modified"):
            continue
        key = tag.rsplit("-", 1)[0]
        ref = [input_brightness(v) for v in views(read(HOME, key))]
        base = views(read(OUT, tag + "-fill"))
        for label in ("wide", "bounded"):
            new = views(read(OUT, tag + "-" + label))
            row[label + "_lower"] = [
                changed_lower(a, b) for a, b in zip(base, new, strict=True)
            ]
            scores = [measure(*r) for r in zip(ref, base, new, strict=True)]
            for field, k in [("fill", "original"), (label, "anchored")]:
                row[field] = [s[k][:2] for s in scores]
        print(
            tag,
            np.array([row[x] for x in ["fill", "wide", "bounded"]])
            .mean(1)
            .round(4)
            .tolist(),
            flush=True,
        )
    for angle in (0, 1, 2):
        comparison(records, angle)
    (ROOT / "docs/experimentos" / (LABEL + ".json")).write_text(
        json.dumps(records, indent=2) + "\n"
    )


if __name__ == "__main__":
    if "--audit" not in sys.argv:
        prepare()
    audit()
