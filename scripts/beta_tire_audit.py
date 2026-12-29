"""Compare each frame against both the adjusted chassis and frozen control."""

import json
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from beta_tire_surface import CHASSIS, BASE, SOURCES, TREAD, ROOT
from beta_chassis_fit import ROLES
from beta_chassis_review import normalized, framing, compare


def inputs(k, i, t):
    trial = BASE / "renders" / f"{k}-{i}-{t:02d}.png"
    old = TREAD / k / "renders" / f"after-{t:02d}.png"
    if k in ("cat", "capy"):
        if i:
            old = (
                TREAD.parent
                / "tire-surface"
                / "renders"
                / f"{k}-{i}-before-{t:02d}.png"
            )
        return [old, old, trial]
    if i:
        old = CHASSIS / "renders" / f"{k}-{i}-before-{t:02d}.png"
    return [old, CHASSIS / "renders" / f"{k}-{i}-fit-{t:02d}.png", trial]


def review():
    report = {}
    prior = json.loads((ROOT / "docs/experimentos/chassis-motion.json").read_text())
    boards = [Image.new("RGB", (648, 808), "#eaf0f5") for _ in range(24)]
    for row, (k, folder) in enumerate(SOURCES.items()):
        refs = []
        for role in ROLES:
            with Image.open(folder / "references" / (role + ".png")) as im:
                refs.append(normalized(im.convert("RGBA"), framing(im)))
        report[k] = []
        for level in range(3):
            frames = []
            charts = {}
            for t, board in enumerate(boards):
                pics = []
                alpha = None
                for idx, path in enumerate(inputs(k, level, t)):
                    if idx == 1 and k not in prior:
                        pics.append(pics[0])
                        continue
                    with Image.open(path) as im:
                        if idx == 1 or (idx == 0 and k not in prior):
                            alpha = np.array(im.getchannel("A"))
                        if idx == 2 and not np.array_equal(alpha, im.getchannel("A")):
                            raise ValueError("Alpha changed")
                        tiles = [
                            im.crop(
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
                            charts[idx] = [framing(v) for v in tiles]
                        pics.append(
                            [
                                normalized(tile, chart)
                                for tile, chart in zip(tiles, charts[idx], strict=True)
                            ]
                        )
                values = []
                for ref, a, b, c in zip(refs, *pics, strict=True):
                    original, base = compare(ref, a, b)
                    _, trial = compare(ref, a, c)
                    values.append([original, base, trial])
                frames.append(values)
                if level:
                    continue
                draw = ImageDraw.Draw(board)
                draw.rectangle((0, 0, 648, 44), fill="#152f49")
                top = 44 + row * 191
                draw.text(
                    (324, top + 14),
                    ["Táxi", "Gato", "Capivara", "Viatura"][row],
                    font=ImageFont.truetype("arial.ttf", 18),
                    anchor="mm",
                    fill="#152f49",
                )
                for col, views in enumerate(pics[1:]):
                    draw.text(
                        (162 + 324 * col, 22),
                        ["Antes", "Material separado"][col],
                        font=ImageFont.truetype("arial.ttf", 21),
                        anchor="mm",
                        fill="white",
                    )
                    tile = Image.fromarray(views[1])
                    x, y, r, b = tile.getchannel("A").getbbox()
                    mid = round(x + 0.33 * (r - x))
                    crop = tile.crop((mid - 74, b - 73, mid + 74, b + 3)).resize(
                        (310, 159), Image.Resampling.LANCZOS
                    )
                    board.paste(crop, (7 + 324 * col, top + 29), crop)
            values = np.asarray(frames)
            diff = values[:, :, 1:] - values[:, :, :1]
            ok = (
                (diff[:, :, :, 0] >= 0)
                & (diff[:, :, :, 1] <= 0)
                & (diff[:, :, :, 2] <= 0)
            )
            if k in prior and (
                ok[:, :, 0].sum() != prior[k][level]["passed"]
                or not np.allclose(
                    values[:, :, :2].mean((0, 1)), prior[k][level]["means"]
                )
            ):
                raise ValueError("Control mismatch")
            change = values[:, :, 2] - values[:, :, 1]
            entry = dict(
                mean=values.mean((0, 1)).tolist(),
                passed=ok.sum((0, 1)).tolist(),
                recovered=int((~ok[:, :, 0] & ok[:, :, 1]).sum()),
                lost=int((ok[:, :, 0] & ~ok[:, :, 1]).sum()),
                worst=change.max((0, 1)).tolist(),
                per_view=change.mean(0).tolist(),
            )
            report[k].append(entry)
            print(
                k,
                level,
                entry["passed"],
                entry["recovered"],
                entry["lost"],
                np.round(change.mean((0, 1)), 3),
                flush=True,
            )
    boards[9].save(BASE / "phone.png")
    pal = Image.fromarray(np.vstack([np.asarray(f) for f in boards[::6]])).quantize(256)
    seq = [f.quantize(palette=pal, dither=Image.Dither.NONE) for f in boards]
    seq[0].save(
        BASE / "phone.gif", save_all=True, append_images=seq[1:], duration=100, loop=0
    )
    (ROOT / "docs/experimentos" / (BASE.name + ".json")).write_text(
        json.dumps(report, indent=2) + "\n"
    )


if __name__ == "__main__":
    review()
