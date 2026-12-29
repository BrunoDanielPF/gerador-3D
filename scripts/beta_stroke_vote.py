"""Restrict majority-color replacement to repeated strokes on vehicles."""

from pathlib import Path
import sys
import json
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_hidden_color import (
    OUT,
    HOME,
    DETAIL,
    ROOT,
    CARS,
    images,
    read,
    tile,
    measure,
    godot,
    update,
    image_and_buffer,
    recorded_paint_masks,
)
from private_studio.detail_guard import detail_mask, FALLBACK

BASE = OUT / "stroke"


def prepare():
    src = BASE / "source"
    src.mkdir(parents=True, exist_ok=True)
    for k in CARS:
        job = HOME / "jobs" / k
        old = image_and_buffer(job / "model.glb")[0]
        before = image_and_buffer(DETAIL / k / "detail/model.glb")[0]
        after = image_and_buffer(OUT / "angular" / k / "angular/model.glb")[0]
        with Image.open(job / "diagnostics/model-conflicts.png") as im:
            seen, missing, protected = recorded_paint_masks(np.array(im.convert("RGB")))
        mask = detail_mask(old, seen & ~protected & ~(old == FALLBACK).all(2))
        keep = mask & ~protected & ~missing
        new = Image.fromarray(np.where(keep[:, :, None], after, before))
        stage = BASE / k
        stage.mkdir(exist_ok=True)
        update(job, stage, "model.glb", old, new)
        (src / (k + ".glb")).write_bytes((stage / "model.glb").read_bytes())
    (BASE / "sources.json").write_text(
        json.dumps([dict(id=k, unlit=True) for k in CARS])
    )
    godot(BASE, "render_beta.gd", [], False)


def audit():
    rows = {}
    board = Image.new("RGB", (810, 124 + 170 * len(CARS)), "white")
    draw = ImageDraw.Draw(board)
    draw.rectangle((0, 0, 810, 50), fill="#173449")
    for j, title in enumerate(["Referência", "Repintura", "Consenso", "Só traços"]):
        draw.text(
            (100 + 202 * j, 25),
            title,
            font=ImageFont.truetype("arial.ttf", 23),
            anchor="mm",
            fill="white",
        )
    for i, k in enumerate(CARS):
        ref, orig, base, new = images(k, True)
        result = read(BASE, k)
        rows[k] = [
            measure(tile(ref, j), tile(base, j), tile(result, j)) for j in range(8)
        ]
        for j, im in enumerate([ref, base, new, result]):
            pic = Image.fromarray(tile(im, 5))
            if i == 0:
                crop = pic.crop((315, 268, 415, 323)).resize((200, 110))
                board.paste(crop, (j * 202, 52), crop)
            pic = pic.crop(pic.getchannel("A").getbbox())
            pic.thumbnail((200, 140), Image.Resampling.LANCZOS)
            board.paste(
                pic,
                (100 + j * 202 - pic.width // 2, 245 + 150 * i - pic.height // 2),
                pic,
            )
        if k == "cars__Taxi":
            a = [tile(im, 5) for im in [orig, base, new, result]]
            rows["roof"] = [
                float((x[279:286, 342:378, :3].mean(2) < 90).mean()) for x in a
            ]
            rows["label"] = [
                float(
                    np.abs(
                        x[288:308, 339:377, :3].astype(float)
                        - a[0][288:308, 339:377, :3]
                    ).mean()
                )
                for x in a
            ]
            print(rows["roof"], rows["label"])
        delta = np.array([np.subtract(r["anchored"], r["original"]) for r in rows[k]])
        print(k, delta.mean(0)[:2].round(6), delta.max(0)[:2], delta.sum(0)[3:])
    board.save(BASE / "phone.png")
    (ROOT / "docs/experimentos/stroke-vote.json").write_text(
        json.dumps(rows, indent=2) + "\n"
    )


if __name__ == "__main__":
    prepare()
    audit()
