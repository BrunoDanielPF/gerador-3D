"""Lock framing at rest and compare animation with the corresponding source."""

import json
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from beta_chassis_fit import SOURCES, OUT, TREAD, ROOT, ROLES


def framing(im):
    x, y, r, b = im.getchannel("A").point(lambda p: 255 if p > 127 else 0).getbbox()
    side = max(r - x, b - y)
    return (side / 320, 0, (x + r - side) / 2, 0, side / 320, (y + b - side) / 2)


def normalized(im, frame):
    return np.asarray(
        im.transform(
            (320, 320), Image.Transform.AFFINE, frame, Image.Resampling.BILINEAR
        )
    )


def compare(ref, before, after):
    mask, a, b = [im[:, :, 3] > 127 for im in (ref, before, after)]
    valid = (ref[:, :, 3] > 220) & (before[:, :, 3] > 220) & (after[:, :, 3] > 220)
    y = np.nonzero(mask)[0]
    floor = valid.copy()
    floor[: int(y.max() - 0.2 * np.ptp(y))] = False
    if floor.sum() < 100:
        raise ValueError("Missing overlap")

    def metrics(pic, m):
        delta = np.abs(pic[:, :, :3].astype("f") - ref[:, :, :3])
        return [
            (mask & m).sum() / (mask | m).sum(),
            delta[valid].mean(),
            delta[floor].mean(),
        ]

    return [metrics(before, a), metrics(after, b)]


def audit():
    report = json.loads((OUT / "plan.json").read_text())
    frames = [Image.new("RGB", (750, 888), "#edf2f6") for _ in range(24)]
    for row, (key, folder) in enumerate(SOURCES.items()):
        refs = []
        for role in ROLES:
            with Image.open(folder / "references" / (role + ".png")) as im:
                refs.append(normalized(im.convert("RGBA"), framing(im)))
        charts = []
        values = []
        for t, board in enumerate(frames):
            draw = ImageDraw.Draw(board)
            draw.rectangle((0, 0, 750, 48), fill="#142e45")
            top = 48 + 210 * row
            draw.text(
                (375, top + 14),
                ["Táxi", "Gato", "Capivara", "Viatura"][row],
                font=ImageFont.truetype("arial.ttf", 18),
                fill="#15304a",
                anchor="mm",
            )
            pics = [refs]
            for idx, path in enumerate(
                [
                    TREAD / key / "renders" / f"after-{t:02d}.png",
                    OUT / "renders" / f"{key}-{t:02d}.png",
                ]
            ):
                with Image.open(path) as atlas:
                    tiles = [
                        atlas.crop(
                            (
                                j % 4 * 384,
                                j // 4 * 384,
                                j % 4 * 384 + 384,
                                j // 4 * 384 + 384,
                            )
                        )
                        for j in range(8)
                    ]
                    if not t:
                        charts.append([framing(v) for v in tiles])
                    pics.append(
                        [
                            normalized(tile, charts[idx][j])
                            for j, tile in enumerate(tiles)
                        ]
                    )
            values.append([compare(*group) for group in zip(*pics, strict=True)])
            for col, views in enumerate(pics):
                draw.text(
                    (125 + col * 250, 24),
                    ["Referência", "Anterior", "Proporções"][col],
                    font=ImageFont.truetype("arial.ttf", 20),
                    fill="white",
                    anchor="mm",
                )
                im = Image.fromarray(views[0])
                if row in (1, 2):
                    im = im.crop((0, 135, 320, 320))
                im = im.resize(
                    (215, int(im.height * 215 / 320)), Image.Resampling.LANCZOS
                )
                if im.height > 180:
                    im = im.crop((0, im.height - 180, 215, im.height))
                board.paste(im, (17 + col * 250, top + 28 + (180 - im.height) // 2), im)
        v = np.array(values)
        diff = v[:, :, 1] - v[:, :, 0]
        report[key].update(
            mean=v.mean((0, 1)).tolist(),
            per_view=v.mean(0).tolist(),
            min_iou_gain=float(diff[:, :, 0].min()),
            worst_color=float(diff[:, :, 1].max()),
            worst_floor=float(diff[:, :, 2].max()),
        )
        print(
            key,
            v.mean((0, 1)),
            diff[:, :, 0].min(),
            diff[:, :, 1:].max((0, 1)),
            flush=True,
        )
    frames[0].save(OUT / "phone.png")
    pal = Image.fromarray(np.vstack([np.asarray(f) for f in frames[::6]])).quantize(256)
    seq = [f.quantize(palette=pal, dither=Image.Dither.NONE) for f in frames]
    seq[0].save(
        OUT / "phone.gif", save_all=True, append_images=seq[1:], duration=100, loop=0
    )
    (ROOT / "docs/experimentos/chassis-fit.json").write_text(
        json.dumps(report, indent=2) + "\n"
    )


if __name__ == "__main__":
    audit()
