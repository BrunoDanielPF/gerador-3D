"""Compare unlit GLBs at identical camera poses after palette correction."""

from pathlib import Path
import sys
import json
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_surface_consensus import ROOT, OUT, CASES
from scripts.beta_arc_compare import evaluate, ANGLES
from private_studio.drawn_eyes import detect, references


def run():
    stats = json.loads((OUT / "stats.json").read_text())
    extra = json.loads((OUT / "forehead" / "stats.json").read_text())
    sheet = Image.new("RGB", (1000, 1160), "#eff2f5")
    draw = ImageDraw.Draw(sheet)
    for i, title in enumerate(["Referência", "Volume", "Tons", "Tons e riscos"]):
        draw.text(
            (125 + i * 250, 24),
            title,
            font=ImageFont.truetype("arial.ttf", 22),
            anchor="mm",
            fill="#15364f",
        )
    modes = ["baseline", "tone", "repair"]
    for n, (k, name) in enumerate(CASES.items()):
        folder = ROOT / "data/models" / name
        group = detect(references(folder)) if f"{k}-0" in extra else None
        for level in range(3):
            key = f"{k}-{level}"
            frames = [
                np.asarray(
                    Image.open(OUT / f"renders/{key}-{mode}.png").convert("RGBA")
                )
                for mode in modes
            ]
            if extra.get(key):
                frames.append(
                    np.asarray(
                        Image.open(OUT / f"forehead/renders/{key}.png").convert("RGBA")
                    )
                )
            stats[key]["forehead"] = extra.get(key)
            data = stats[key]["views"] = {}
            for j, role in enumerate(ANGLES):
                x, y = j % 4 * 768, j // 4 * 768
                pics = [a[y : y + 768, x : x + 768] for a in frames]
                with Image.open(folder / "references" / (role + ".png")) as file:
                    ref, scale, offset, scores = evaluate(
                        np.array(file.convert("RGBA")), pics
                    )
                data[role] = dict(zip([*modes, "forehead"], scores))
                if level == 0 and ((group and j < 2) or (not group and j == 1)):
                    if group:
                        u, v = np.rint(
                            np.mean([f["center"] for f in group[role]], axis=0) * scale
                            + offset
                        ).astype(int)
                        row = n * 2 + j
                        radius = 132
                    else:
                        u, v = 384, 335
                        row = n + 2
                        radius = 305
                    for col, pic in enumerate([ref, *pics[:3]]):
                        h = int(radius * 0.73)
                        tile = (
                            Image.fromarray(pic)
                            .crop((u - radius, v - h, u + radius, v + h))
                            .resize((248, 182))
                        )
                        sheet.paste(tile, (col * 250 + 1, 50 + row * 185), tile)
                    if len(pics) > 3:
                        if j == 0:
                            face = Image.new("RGB", (900, 510), "#eff2f5")
                            d = ImageDraw.Draw(face)
                            for idx, label in enumerate(
                                ["Referência", "Antes", "Testa ajustada"]
                            ):
                                d.text(
                                    (idx * 300 + 150, 23),
                                    label,
                                    font=ImageFont.truetype("arial.ttf", 22),
                                    anchor="mm",
                                    fill="#15364f",
                                )
                        for idx, pic in enumerate([ref, pics[0], pics[-1]]):
                            tile = (
                                Image.fromarray(pic)
                                .crop((u - 120, v - 90, u + 120, v + 90))
                                .resize((298, 224))
                            )
                            face.paste(tile, (idx * 300, 50 + j * 230), tile)
                        face.save(OUT / "forehead/comparison.png")
    sheet.save(OUT / "comparison.png")
    (ROOT / "docs/experimentos/surface-consensus.json").write_text(
        json.dumps(stats, indent=2) + "\n"
    )


if __name__ == "__main__":
    run()
