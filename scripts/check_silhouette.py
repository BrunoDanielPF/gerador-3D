"""Render experimental GLBs in Godot and compare to source renders without refitting."""

import sys
import subprocess
import json
import shutil
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_manifest import HOME, ROOT, sha

BASE = HOME.parent / "silhouette-v1"
VIEW = BASE / "godot"


def render(names):
    items = []
    (VIEW / "source").mkdir(exist_ok=True, parents=True)
    for key in names:
        folder = BASE / key
        original = HOME / "review" / "source" / (key + ".glb")
        if (
            sha(original)
            != json.loads((HOME / "jobs" / key / "result.json").read_text())[
                "model_sha256"
            ]
        ):
            raise ValueError("Original changed")
        if not (folder / "model.json").exists():
            raise ValueError("Missing trial")
        for path in sorted(folder.glob("model*.json")):
            mesh = path.with_suffix(".glb")
            digest = json.loads(path.read_text())["sha256"]
            if sha(mesh) != digest:
                raise ValueError(key)
            tag = key + path.stem[5:]
            shutil.copyfile(mesh, VIEW / "source" / (tag + ".glb"))
            items.append(dict(id=tag, unlit=True))
    if not items:
        raise ValueError("No variants")
    (VIEW / "sources.json").write_text(json.dumps(items))
    subprocess.run(
        [
            shutil.which("godot_console"),
            "--audio-driver",
            "Dummy",
            "--resolution",
            "48x48",
            "--position",
            "-1000,-1000",
            "--path",
            HOME / "godot",
            "--script",
            ROOT / "scripts/render_beta.gd",
            "--",
            VIEW,
        ],
        check=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def read(folder, key):
    with Image.open(folder / "renders" / (key + ".png")) as image:
        if image.size != (3072, 1536):
            raise ValueError(image.size)
        return np.asarray(image.convert("RGBA"))


def tile(im, index):
    x, y = index % 4 * 768, index // 4 * 768
    return im[y : y + 768, x : x + 768]


def score(images):
    masks = [im[:, :, 3] > 127 for im in images]
    common = (
        cv2.erode(
            np.logical_and.reduce(masks).astype("uint8"), np.ones((5, 5), "uint8")
        )
        > 0
    )
    if common.sum() < 100:
        raise ValueError("No overlapping area")
    colors = [im[:, :, :3].astype("f") for im in images]
    edge = [
        cv2.Canny(cv2.cvtColor(im, cv2.COLOR_RGB2GRAY), 35, 75) > 0 for im in images
    ]

    def distances(e):
        return cv2.distanceTransform((~e).astype("uint8"), cv2.DIST_L2, 5)

    def missed(a, b):
        return ((distances(b) > 3) & a & common).sum()

    def result(i):
        iou = (masks[0] & masks[i]).sum() / (masks[0] | masks[i]).sum()
        color = np.abs(colors[0] - colors[i])[common].mean()
        total = (edge[i] & common).sum() + (edge[0] & common).sum()
        drift = (missed(edge[0], edge[i]) + missed(edge[i], edge[0])) / max(1, total)
        return [float(iou), float(color), float(drift)]

    return [result(1), result(2)]


def audit(names, rows):
    board = Image.new("RGB", (810, 54 + len(rows) * 228), "white")
    draw = ImageDraw.Draw(board)
    draw.rectangle((0, 0, 810, 54), fill="#162d43")
    for i, title in enumerate(("Entrada", "Original", "Teste no Godot")):
        draw.text(
            (135 + 270 * i, 27),
            title,
            font=ImageFont.load_default(20),
            anchor="mm",
            fill="white",
        )
    data = {}
    for key in names:
        ref = read(HOME, key)
        original = read(HOME / "review", key)
        test = read(VIEW, key)
        scores = []
        for i in range(8):
            images = [tile(im, i) for im in (ref, original, test)]
            scores.append(score(images))
            if (key, i) in rows:
                j = rows.index((key, i))
                for n, img in enumerate(images):
                    obj = Image.fromarray(img)
                    obj = obj.crop(obj.getchannel("A").getbbox())
                    obj.thumbnail((258, 210), Image.Resampling.LANCZOS)
                    board.paste(
                        obj,
                        (
                            n * 270 + (270 - obj.width) // 2,
                            54 + j * 228 + (228 - obj.height) // 2,
                        ),
                        obj,
                    )
                draw.line(
                    (0, 54 + (j + 1) * 228 - 1, 810, 54 + (j + 1) * 228 - 1),
                    fill="#bdd0da",
                )
        data[key] = np.round(scores, 6).tolist()
    board.save(BASE / "comparison.png")
    return data


if __name__ == "__main__":
    names = list(
        json.loads((ROOT / "docs/experimentos/silhouette-v1.json").read_text())
    )
    rows = [
        ("furniture__Chair", 2),
        ("furniture__Chair", 1),
        ("cars__Cop", 3),
        ("farmanimal__Cow", 5),
        ("animatedmen__Male_Shirt", 1),
        ("cutemonsters__Bat", 1),
    ]
    filename = "godot-silhouette.json"
    if "--priority" in sys.argv:
        from private_studio.silhouette import bake
        from app.asset_attributes import load_paint_mesh

        BASE = BASE / "priority"
        VIEW = BASE / "godot"
        filename = "godot-priority.json"
        names = ["cutemonsters__Bat", "cutemonsters__Bee", "animatedmen__Male_Shirt"]
        rows = [(k, i) for k in names for i in [0, 1]]
        for key in names:
            source = HOME / "jobs" / key
            out = BASE / key
            out.mkdir(exist_ok=True, parents=True)
            model, _ = bake(
                load_paint_mesh(source / "model.glb"), source, front_priority=True
            )
            model.export(out / "model.glb")
            (out / "model.json").write_text(
                json.dumps(dict(sha256=sha(out / "model.glb")))
            )
    render(names)
    report = audit(names, rows)
    (ROOT / "docs/experimentos" / filename).write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf8"
    )
