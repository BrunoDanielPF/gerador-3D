"""Measure torso projection before and after a shared front-face mask."""

import json
import sys
import shutil
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_bounded_face import (
    HOME,
    ROOT,
    STEMS,
    views,
    read,
    input_brightness,
    godot,
    measure,
    load_paint_mesh,
    parallel_cameras,
    frontal,
    update,
)
from private_studio.diagonal_fill import project

PRIOR = HOME.parent / "shared-face"
RETAIN = "--retain" in sys.argv
LABEL = "body-retained" if RETAIN else "body-face"
OUT = HOME.parent / LABEL


def preserve(candidate, prior, mask):
    if mask.mode != "1" or candidate.size != prior.size or candidate.size != mask.size:
        raise ValueError("Invalid UV mask")
    return Image.composite(prior, candidate, mask)


def prepare():
    records = json.loads((PRIOR / "plans.json").read_text())
    if RETAIN:
        probe = json.loads((HOME.parent / "body-face/plans.json").read_text())
        records = {
            tag: row for tag, row in records.items() if probe[tag].get("unlinked")
        }
    items = []
    src = OUT / "source"
    src.mkdir(parents=True, exist_ok=True)
    for tag, row in records.items():
        if not row.get("modified"):
            continue
        print(tag, flush=True)
        key, i = tag.rsplit("-", 1)
        stem = STEMS[int(i)]
        job = HOME / "jobs" / key
        mesh = load_paint_mesh(job / (stem + ".glb"))
        old = np.asarray(mesh.visual.material.baseColorTexture.convert("RGB"))
        cameras = parallel_cameras(mesh, job)
        with Image.open(job / "diagnostics" / (stem + "-conflicts.png")) as im:
            modes, stats = project(
                mesh,
                cameras,
                np.asarray(im.convert("RGB")),
                spread=True,
                retain_mask=RETAIN,
            )
        row["unlinked"] = stats["unlinked"]
        if stats["unlinked"] and not RETAIN:
            print(tag, "unlinked", stats["unlinked"], flush=True)
            continue
        mesh.visual.material.baseColorTexture = modes["spread"]
        result, _ = frontal(mesh, cameras, wide=True, restrict=True, plan=row["region"])
        for label, image in [("body", modes["spread"]), ("joint", result["front"])]:
            if RETAIN:
                prior = load_paint_mesh(
                    PRIOR / "source" / (tag + "-fill.glb")
                ).visual.material.baseColorTexture.convert("RGB")
                image = preserve(image, prior, modes["isolated"])
                row["protected"] = int(np.asarray(modes["isolated"]).sum())
            target = OUT / label
            target.mkdir(exist_ok=True)
            update(job, target, stem + ".glb", old, image)
            shutil.copyfile(
                target / (stem + ".glb"), src / (tag + "-" + label + ".glb")
            )
            items.append(dict(id=tag + "-" + label, unlit=True))
        (OUT / "progress.json").write_text(json.dumps(records))
    (OUT / "sources.json").write_text(json.dumps(items))
    (OUT / "plans.json").write_text(json.dumps(records))
    if items:
        godot(OUT, "render_beta.gd", [], False)


def regional_error(ref, rendered):
    """Separate composition offset from texture error on the same visible pixels."""
    import cv2
    from app.regional_projection import grid

    target = rendered[0][:, :, 3] > 180
    if any(
        not np.array_equal(rendered[0][:, :, 3], im[:, :, 3]) for im in rendered[1:]
    ):
        raise ValueError("Different model silhouettes")
    c, w = grid(ref[:, :, 3] > 180)
    other, span = grid(target)
    ratio = span / w
    transform = np.column_stack([np.eye(2) * ratio, other - ratio * c])
    aligned = cv2.warpAffine(ref, transform, target.shape[::-1])
    valid = (
        cv2.erode(
            (target & (aligned[:, :, 3] > 180)).astype("uint8"),
            np.ones((7, 7), "uint8"),
        )
        > 0
    )
    y = np.nonzero(target)[0]
    height = (np.arange(len(target))[:, None] - y.min()) / np.ptp(y)
    scores = {}
    for name, select in [
        ("upper", height < 0.4),
        ("lower", height >= 0.6),
        ("all", True),
    ]:
        pixels = valid & select
        if pixels.sum() < 100:
            raise ValueError("Insufficient overlap")
        scores[name] = [
            round(
                float(abs(im[pixels, :3].astype("f") - aligned[pixels, :3]).mean()), 5
            )
            for im in rendered
        ]
    return scores


def audit():
    records = json.loads((OUT / "plans.json").read_text())
    result = {}
    rows = []
    for tag, row in records.items():
        if "unlinked" not in row:
            continue
        result[tag] = dict(unlinked=row["unlinked"])
        if RETAIN:
            result[tag]["protected"] = row["protected"]
        if row["unlinked"] and not RETAIN:
            continue
        key = tag.rsplit("-", 1)[0]
        ref = [input_brightness(v) for v in views(read(HOME, key))]
        images = [ref]
        for name in ("bounded", "body", "joint"):
            images.append(
                views(read(PRIOR if name == "bounded" else OUT, tag + "-" + name))
            )
        result[tag]["aligned_rgb"] = [
            regional_error(r, group) for r, *group in zip(*images, strict=True)
        ]
        for label, other in zip(["body", "joint"], images[2:], strict=True):
            scores = [measure(*r) for r in zip(ref, images[1], other, strict=True)]
            result[tag]["bounded"] = [s["original"][:2] for s in scores]
            result[tag][label] = [s["anchored"][:2] for s in scores]
        print(
            tag,
            [
                np.mean(result[tag][k], 0).round(3).tolist()
                for k in ["bounded", "body", "joint"]
            ],
            flush=True,
        )
        if tag.endswith("-0"):
            rows.append(images)
    (ROOT / "docs/experimentos" / (LABEL + ".json")).write_text(
        json.dumps(result, indent=2) + "\n"
    )
    if rows:
        for angle in [0, 1, 2, 4, 7]:
            panel = Image.new("RGB", (1000, 56 + 253 * len(rows)), "white")
            draw = ImageDraw.Draw(panel)
            draw.rectangle((0, 0, 1000, 55), fill="#163449")
            for x, title in enumerate(
                ["Referência", "Só rosto", "Oito vistas", "Corpo e rosto"]
            ):
                draw.text(
                    (125 + x * 250, 27),
                    title,
                    font=ImageFont.truetype("arial.ttf", 22),
                    anchor="mm",
                    fill="white",
                )
            for y, images in enumerate(rows):
                for x, frames in enumerate(images):
                    im = Image.fromarray(frames[angle])
                    im = im.crop(im.getchannel("A").getbbox())
                    im.thumbnail((244, 244), Image.Resampling.LANCZOS)
                    panel.paste(
                        im,
                        (125 + 250 * x - im.width // 2, 182 + 253 * y - im.height // 2),
                        im,
                    )
            panel.save(OUT / f"comparison-{angle}.png")


if __name__ == "__main__":
    if "--audit" not in sys.argv:
        prepare()
    audit()
