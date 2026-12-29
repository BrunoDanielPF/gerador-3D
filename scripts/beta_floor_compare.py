"""Measure lower body color on common visible pixels throughout a revolution."""

import json
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from beta_clearance import ROOT, TREAD, SOURCES

BASE = TREAD.parent / "clearance"
PAINT = TREAD.parent / "clearance-paint"


def align(mask, source):
    y, x = np.where(mask)
    pic = source.crop(source.getchannel("A").getbbox())
    w, h = int(np.ptp(x)) + 1, int(np.ptp(y)) + 1
    scale = max(w, h) / max(pic.size)
    pic = pic.resize(
        tuple(round(n * scale) for n in pic.size), Image.Resampling.LANCZOS
    )
    out = Image.new("RGBA", (384, 384))
    left, top = int(x.min() + (w - pic.width) / 2), int(y.min() + (h - pic.height) / 2)
    out.paste(pic, (left, top))
    a = np.array(out)
    a[: int(y.max() - 0.2 * h), :, 3] = 0
    return a


def compare():
    report = {}
    boards = [Image.new("RGB", (744, 736), "#eef2f7") for _ in range(24)]
    for row, (key, folder) in enumerate(SOURCES.items()):
        refs = []
        errors = []
        for t, board in enumerate(boards):
            d = ImageDraw.Draw(board)
            d.rectangle((0, 0, 744, 44), fill="#172f49")
            d.text(
                (372, 60 + row * 172),
                ["Táxi", "Gato", "Capivara", "Viatura"][row],
                fill="#172f49",
                font=ImageFont.truetype("arial.ttf", 19),
                anchor="mm",
            )
            paths = [
                TREAD / key / "renders" / f"after-{t:02d}.png",
                BASE / "renders" / f"{key}-{t:02d}.png",
                PAINT / "renders" / f"{key}-{t:02d}.png",
            ]
            atlas = []
            for col, path in enumerate(paths):
                d.text(
                    (124 + col * 248, 22),
                    ["Anterior", "Recorte", "Pintura"][col],
                    font=ImageFont.truetype("arial.ttf", 20),
                    anchor="mm",
                    fill="white",
                )
                with Image.open(path) as im:
                    atlas.append(np.array(im))
                    x, y = [(170, 238), (193, 294), (181, 294), (174, 242)][row]
                    tile = im.crop((384 + x - 63, y - 36, 384 + x + 63, y + 36)).resize(
                        (244, 139), Image.Resampling.LANCZOS
                    )
                    board.paste(tile, (2 + col * 248, 74 + row * 172), tile)
            if not np.array_equal(atlas[0][:, :, 3], atlas[2][:, :, 3]):
                raise ValueError("Alpha drift")
            for i, role in enumerate(
                [
                    "front",
                    "front_left",
                    "left",
                    "back_left",
                    "back",
                    "back_right",
                    "right",
                    "front_right",
                ]
            ):
                top, left = i // 4 * 384, i % 4 * 384
                rgb = [a[top : top + 384, left : left + 384] for a in atlas]
                if t == 0:
                    with Image.open(folder / "references" / (role + ".png")) as source:
                        refs.append(
                            align(rgb[0][:, :, 3] > 127, source.convert("RGBA"))
                        )
                ref = refs[i]
                valid = np.logical_and.reduce([v[:, :, 3] > 220 for v in [ref, *rgb]])
                if valid.sum() < 100:
                    raise ValueError("Small region")
                errors.append(
                    [
                        float(abs(v[valid, :3].astype(float) - ref[valid, :3]).mean())
                        for v in rgb
                    ]
                )
        e = np.array(errors)
        report[key] = dict(
            mean=e.mean(0).tolist(),
            by_view=e.reshape(24, 8, 3).mean(0).tolist(),
            worst=(e - e[:, :1]).max(0).tolist(),
            better=(e < e[:, :1]).sum(0).tolist(),
        )
        print(key, report[key]["mean"], report[key]["worst"], flush=True)
    boards[9].save(BASE / "compare.png")
    pal = Image.fromarray(np.vstack([np.asarray(f) for f in boards[::6]])).quantize(256)
    seq = [f.quantize(palette=pal, dither=Image.Dither.NONE) for f in boards]
    seq[0].save(
        BASE / "compare.gif", save_all=True, append_images=seq[1:], duration=100, loop=0
    )
    (ROOT / "docs/experimentos/floor-compare.json").write_text(
        json.dumps(report, indent=2) + "\n"
    )


if __name__ == "__main__":
    compare()
