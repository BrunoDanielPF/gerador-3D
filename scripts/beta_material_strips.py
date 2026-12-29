"""Measure strip correspondence on fixed GLBs and rendered references."""

from pathlib import Path
import json
import sys
import shutil
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_manifest import HOME, ROOT, sha
from scripts.beta_wheel_review import godot
from scripts.check_silhouette import read, score, tile
from private_studio.paint import proposals
from private_studio.paint_package import update

KEYS = [
    "animatedwomen__Female_Dress",
    "farmanimal__Zebra",
    "publictransport__Bicycle",
    "furniture__Plant",
    "cutemonsters__Cthulhu",
    "animatedmen__Male_Casual",
    "farmanimal__Cow",
    "cars__Taxi",
    "furniture__Bed",
    "cutemonsters__Bat",
]
OUT = HOME.parent / "material-strips"
METHODS = ["anchored", "materials"]


def prepare():
    for k in KEYS:
        job = HOME / "jobs" / k
        out = OUT / k
        out.mkdir(exist_ok=True, parents=True)
        if (out / "measure.json").exists():
            continue
        stats, variants = proposals(job, "model", materials=True)
        for name in METHODS:
            f = out / name
            f.mkdir(exist_ok=True)
            update(
                job, f, "model.glb", np.asarray(variants["original"]), variants[name]
            )
        stats["input"] = sha(job / "model.glb")
        (out / "measure.json").write_text(json.dumps(stats))


def render():
    items = []
    src = OUT / "source"
    src.mkdir(exist_ok=True)
    for k in KEYS:
        job = HOME / "jobs" / k
        stats = json.loads((OUT / k / "measure.json").read_text())
        if stats["input"] != sha(job / "model.glb") or stats["input"] != sha(
            HOME / "review/source" / (k + ".glb")
        ):
            raise ValueError("Control changed")
        for name in METHODS:
            tag = k + "-" + name
            shutil.copyfile(OUT / k / name / "model.glb", src / (tag + ".glb"))
            items.append(dict(id=tag, unlit=True))
    (OUT / "sources.json").write_text(json.dumps(items))
    godot(OUT, "render_beta.gd", [], False)


def leakage(ref, im):
    # Count color outliers inside locally uniform reference areas, in both silhouettes.
    mask = (ref[:, :, 3] > 245) & (im[:, :, 3] > 245)
    rgb = ref[:, :, :3]
    kernel = np.ones((7, 7), "uint8")
    stable = (cv2.dilate(rgb, kernel) - cv2.erode(rgb, kernel)).max(2) < 35
    region = stable & (cv2.erode(mask.astype("uint8"), kernel) > 0)
    delta = np.abs(rgb.astype("int16") - im[:, :, :3]).max(2)
    return [int(((delta > 55) & region).sum()), int(region.sum())]


def audit():
    rows = {}
    board = Image.new("RGB", (880, 48 + 190 * len(KEYS)), "white")
    d = ImageDraw.Draw(board)
    d.rectangle((0, 0, 880, 48), fill="#152c42")
    for j, title in enumerate(["Entrada", "Original", "Anterior", "Contornos"]):
        d.text(
            (110 + 220 * j, 24),
            title,
            anchor="mm",
            font=ImageFont.load_default(20),
            fill="white",
        )
    for i, k in enumerate(KEYS):
        images = [read(HOME, k), read(HOME / "review", k)] + [
            read(OUT, k + "-" + m) for m in METHODS
        ]
        ref, orig = images[:2]
        record = dict(
            selected=json.loads((OUT / k / "measure.json").read_text())["selected"]
        )
        for name, img in zip(["original"] + METHODS, images[1:], strict=True):
            if not np.array_equal(orig[:, :, 3], img[:, :, 3]):
                raise ValueError("Silhouette drift")
            metrics = []
            for camera in range(8):
                a, b = tile(ref, camera), tile(img, camera)
                values = score([a, tile(orig, camera), b])[1][1:]
                metrics.append([*np.round(values, 6).tolist(), *leakage(a, b)])
            record[name] = metrics
        rows[k] = record
        for j, frame in enumerate(images):
            pic = Image.fromarray(tile(frame, 1))
            pic = pic.crop(pic.getchannel("A").getbbox())
            pic.thumbnail((212, 182), Image.Resampling.LANCZOS)
            board.paste(
                pic,
                (220 * j + 110 - pic.width // 2, 48 + i * 190 + 95 - pic.height // 2),
                pic,
            )
        d.line((0, 47 + (i + 1) * 190, 880, 47 + (i + 1) * 190), fill="#bdceda")
    board.save(OUT / "comparison.png")
    (ROOT / "docs/experimentos/material-strips.json").write_text(
        json.dumps(rows, indent=2) + "\n"
    )


if __name__ == "__main__":
    prepare()
    render()
    audit()
