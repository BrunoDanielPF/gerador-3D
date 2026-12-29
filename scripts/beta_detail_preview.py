"""Inspect a fixed taxi-sign crop and the animated GLB from a verified package."""

from pathlib import Path
from zipfile import ZipFile
import json
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_detail_guard import (
    KEYS,
    OUT,
    MOTION,
    ROOT,
    METHODS,
    read,
    tile,
    godot,
)
from scripts.beta_wheel_review import frames
from scripts.beta_motion_repaint import HOME


def still():
    k = KEYS[0]
    rows = []
    board = Image.new("RGB", (660, 44 + 4 * 126), "white")
    draw = ImageDraw.Draw(board)
    draw.rectangle((0, 0, 660, 44), fill="#173449")
    for j, label in enumerate(["Entrada", "Repintura", "Traços protegidos"]):
        draw.text(
            (110 + 220 * j, 22),
            label,
            font=ImageFont.truetype("arial.ttf", 19),
            anchor="mm",
            fill="white",
        )
    ref = tile(read(HOME, k), 5)
    for i in range(3):
        images = [tile(read(OUT, f"{k}-{i}-{m}"), 5) for m in METHODS]
        # The roof label is only a validation region. No detector uses these coordinates.
        old = images[0][288:308, 339:377, :3].astype("f")
        rows.append(
            [float(np.abs(im[288:308, 339:377, :3] - old).mean()) for im in images]
        )
        for col, im in enumerate([ref, images[1], images[3]]):
            pic = Image.fromarray(im[268:323, 315:415]).resize(
                (218, 120), Image.Resampling.LANCZOS
            )
            board.paste(pic, (220 * col + 1, 44 + i * 126), pic)
    board.crop((0, 0, 660, 422)).save(OUT / "sign.png")
    print(rows)
    (ROOT / "docs/experimentos/detail-label.json").write_text(
        json.dumps(rows, indent=2) + "\n"
    )


def preview():
    k = KEYS[0]
    base = OUT / "preview"
    src = base / "source"
    src.mkdir(parents=True, exist_ok=True)
    with ZipFile(OUT / "packages" / k / "detail/godot-asset.zip") as z:
        (src / "detail.glb").write_bytes(z.read("motion-0.glb"))
    (src / "repaint.glb").write_bytes(
        (MOTION / k / "after/car/motion-0.glb").read_bytes()
    )
    names = ["repaint", "detail"]
    (base / "sources.json").write_text(
        json.dumps([dict(id=name, motion=True, unlit=True) for name in names])
    )
    godot(base, "render_beta.gd", [], False)
    sequence = []
    for a, b in frames(base, names):
        for x, y in zip(a, b, strict=True):
            assert np.array_equal(np.asarray(x)[:, :, 3], np.asarray(y)[:, :, 3])
        frame = Image.new("RGB", (660, 482), "#edf3f6")
        draw = ImageDraw.Draw(frame)
        draw.rectangle((0, 0, 660, 44), fill="#173449")
        for col, (side, name) in enumerate(
            zip([a, b], ["Repintura", "Traços protegidos"])
        ):
            draw.text(
                (165 + 330 * col, 22),
                name,
                font=ImageFont.truetype("arial.ttf", 20),
                anchor="mm",
                fill="white",
            )
            for i, v in enumerate([5, 2, 1]):
                pic = side[v].copy()
                pic.thumbnail((324, 142))
                frame.paste(
                    pic,
                    (165 + col * 330 - pic.width // 2, 116 + 146 * i - pic.height // 2),
                    pic,
                )
        sequence.append(frame)
    palette = Image.fromarray(
        np.vstack([np.asarray(f) for f in sequence[::6]])
    ).quantize(256)
    out = [im.quantize(palette=palette, dither=Image.Dither.NONE) for im in sequence]
    out[0].save(
        OUT / "comparison.gif",
        save_all=True,
        append_images=out[1:],
        duration=100,
        loop=0,
    )


if __name__ == "__main__":
    still()
    preview()
