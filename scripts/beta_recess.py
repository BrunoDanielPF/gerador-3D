"""Validate local cavity repair and compare unchanged controls in Godot."""

from pathlib import Path
import sys
import json
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_camera_vote import (
    OUT as CAMERA,
    KEYS,
    HOME,
    ROOT,
    sha,
    load_paint_mesh,
    image_and_buffer,
    read,
    tile,
    update,
    measure,
    godot,
    eye_band,
)
from private_studio.recess import repair

OUT = HOME.parent / "recess"


def prepare():
    src = OUT / "source"
    src.mkdir(parents=True, exist_ok=True)
    items = []
    report = {}
    for k in KEYS:
        job = HOME / "jobs" / k
        if sha(job / "model.glb") != sha(HOME / "review/source" / (k + ".glb")):
            raise ValueError("Changed control")
        mesh = load_paint_mesh(job / "model.glb")
        old = image_and_buffer(job / "model.glb")[0]
        report[k] = {}
        for name, base in [
            ("original", old),
            ("nearest", image_and_buffer(CAMERA / k / "nearest/model.glb")[0]),
        ]:
            revised, stats = repair(mesh, job, Image.fromarray(base))
            report[k][name] = stats
            if stats["reason"] != "applied":
                if not np.array_equal(base, np.asarray(revised)):
                    raise ValueError("Modified control")
                continue
            stage = OUT / k / name
            stage.mkdir(exist_ok=True, parents=True)
            update(job, stage, "model.glb", old, revised)
            tag = k + "-" + name
            (src / (tag + ".glb")).write_bytes((stage / "model.glb").read_bytes())
            items.append(dict(id=tag, unlit=True))
        print(k, report[k], flush=True)
    (OUT / "sources.json").write_text(json.dumps(items))
    (OUT / "report.json").write_text(json.dumps(report))
    if items:
        godot(OUT, "render_beta.gd", [], False)


def audit():
    report = json.loads((OUT / "report.json").read_text())
    for k, data in report.items():
        if not any(r["reason"] == "applied" for r in data.values()):
            continue
        ref = read(HOME, k)
        orig = read(HOME / "review", k)
        base = read(CAMERA, k + "-nearest")
        images = [ref, read(CAMERA, k + "-clay"), orig]
        for name, control in [("original", orig), ("nearest", base)]:
            stats = data[name]
            result = (
                read(OUT, k + "-" + name) if stats["reason"] == "applied" else control
            )
            if not np.array_equal(control[:, :, 3], result[:, :, 3]):
                raise ValueError("Silhouette")
            rows = [
                measure(tile(ref, i), tile(control, i), tile(result, i))
                for i in range(8)
            ]
            stats["views"] = rows
            print(
                k,
                name,
                np.mean(
                    [[r[t][:2] for t in ("original", "anchored")] for r in rows], 0
                ),
            )
            if k == "cutemonsters__Skull":
                stats["bands"] = [
                    [eye_band(tile(im, i)) for im in (ref, control, result)]
                    for i in (0, 1, 2, 6, 7)
                ]
            images.append(result)
        board = Image.new("RGB", (1000, 850), "white")
        d = ImageDraw.Draw(board)
        d.rectangle((0, 0, 1000, 50), fill="#173449")
        for col, (im, title) in enumerate(
            zip(
                images,
                ["Referência", "Volume", "Original", "Cavidades", "8 + cavidades"],
                strict=True,
            )
        ):
            d.text(
                (100 + 200 * col, 25),
                title,
                anchor="mm",
                font=ImageFont.truetype("arial.ttf", 22),
                fill="white",
            )
            for line, i in enumerate([0, 1, 2, 7]):
                pic = Image.fromarray(tile(im, i))
                pic = pic.crop(pic.getchannel("A").getbbox())
                pic.thumbnail((196, 196), Image.Resampling.LANCZOS)
                board.paste(
                    pic,
                    (
                        100 + 200 * col - pic.width // 2,
                        150 + 200 * line - pic.height // 2,
                    ),
                    pic,
                )
        board.save(OUT / (k + ".png"))
    (ROOT / "docs/experimentos/recess.json").write_text(
        json.dumps(report, indent=2) + "\n"
    )


if __name__ == "__main__":
    prepare()
    audit()
