"""Three unaltered render crops with a stable camera throughout the loop."""

import numpy as np
import json
from PIL import Image, ImageDraw, ImageFont
from beta_tire_audit import inputs, TREAD, SOURCES, ROOT
from private_studio.tire_surface import choose


def run():
    out = TREAD.parent / "tire-surface"
    reports = {
        m: json.loads((ROOT / "docs/experimentos" / f"tire-{m}.json").read_text())
        for m in ["surface", "fixed"]
    }
    decisions = {k: choose({m: r[k] for m, r in reports.items()}) for k in SOURCES}
    (ROOT / "docs/experimentos/tire-decision.json").write_text(
        json.dumps(decisions, indent=2) + "\n"
    )
    frames = []
    for t in range(24):
        board = Image.new("RGB", (732, 802), "#eaf0f5")
        d = ImageDraw.Draw(board)
        d.rectangle((0, 0, 732, 44), fill="#142e45")
        for i, label in enumerate(["Anterior", "Só rodas", "Rodas e base"]):
            d.text(
                (122 + i * 244, 22),
                label,
                anchor="mm",
                font=ImageFont.truetype("arial.ttf", 20),
                fill="white",
            )
        for j, k in enumerate(SOURCES):
            top = 44 + 189 * j
            d.text(
                (366, top + 14),
                ["Táxi", "Gato", "Capivara", "Viatura"][j],
                font=ImageFont.truetype("arial.ttf", 18),
                anchor="mm",
                fill="#142e45",
            )
            x, y = [(166, 236), (193, 294), (181, 294), (170, 240)][j]
            paths = [
                inputs(k, 0, t)[1],
                *[
                    TREAD.parent / folder / "renders" / f"{k}-0-{t:02d}.png"
                    for folder in ["tire-surface", "tire-fixed"]
                ],
            ]
            for i, path in enumerate(paths):
                with Image.open(path) as atlas:
                    tile = atlas.crop(
                        (384 + x - 61, y - 39, 384 + x + 61, y + 39)
                    ).resize((240, 154), Image.Resampling.LANCZOS)
                    board.paste(tile, (2 + i * 244, top + 31), tile)
        frames.append(board)
    frames[9].save(out / "comparison.png")
    pal = Image.fromarray(np.vstack([np.asarray(f) for f in frames[::6]])).quantize(256)
    seq = [f.quantize(palette=pal, dither=Image.Dither.NONE) for f in frames]
    seq[0].save(
        out / "comparison.gif",
        save_all=True,
        append_images=seq[1:],
        duration=100,
        loop=0,
    )


if __name__ == "__main__":
    run()
