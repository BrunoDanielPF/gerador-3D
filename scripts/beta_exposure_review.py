"""Use a common erased surface to isolate the projected eyes in Godot."""

import json
from pathlib import Path
import sys
from PIL import Image, ImageDraw, ImageFont
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_exposure import ROOT, OUT, PRIOR, CASES, detect, references
from scripts.beta_arc_compare import evaluate, ANGLES
from private_studio.eye_exposure import strokes


def run():
    plan = json.loads((OUT / "plan.json").read_text())
    sheet = Image.new("RGB", (1300, 1340), "#eff2f5")
    draw = ImageDraw.Draw(sheet)
    for i, label in enumerate(
        ["Referência", "Original", "Global", "Pelo focinho", "Com limite"]
    ):
        draw.text(
            (130 + i * 260, 26),
            label,
            font=ImageFont.truetype("arial.ttf", 23),
            anchor="mm",
            fill="#15364f",
        )
    for k, row in plan.items():
        if "skip" in row:
            continue
        folder = ROOT / "data/models" / CASES[k]
        group = detect(references(folder))
        for i in range(3):
            modes = ["original", "global", "local", "guarded", "clean"]
            frames = [
                np.array(
                    Image.open(
                        (PRIOR if m == "original" else OUT) / f"renders/{k}-{m}-{i}.png"
                    ).convert("RGBA")
                )
                for m in modes
            ]
            front_y = 384
            data = row[str(i)] = {}
            for j, role in enumerate(ANGLES):
                x, y = j % 4 * 768, j // 4 * 768
                ref = np.array(
                    Image.open(folder / "references" / (role + ".png")).convert("RGBA")
                )
                views = [f[y : y + 768, x : x + 768] for f in frames]
                target, scale, offset, scores = evaluate(ref, views)
                data[role] = dict(expected=len(group.get(role, [])))
                for m, f, v in zip(modes[:-1], views[:-1], scores[:-1]):
                    v["strokes"] = strokes(views[-1], f)
                    data[role][m] = v
                if not i and j < 4:
                    if j < 3:
                        u, v = np.rint(
                            np.mean([m["center"] for m in group[role]], axis=0) * scale
                            + offset
                        ).astype(int)
                    else:
                        u, v = 384, front_y
                    if j == 0:
                        front_y = v
                    for col, pic in enumerate([target, *views[:-1]]):
                        image = (
                            Image.fromarray(pic)
                            .crop((u - 140, v - 86, u + 140, v + 86))
                            .resize((256, 157))
                        )
                        sheet.paste(
                            image,
                            (2 + 260 * col, 55 + list(CASES).index(k) * 644 + j * 160),
                            image,
                        )
            for mode in modes[:-1]:
                print(
                    k,
                    i,
                    mode,
                    [len(s[mode]["strokes"]) for s in data.values()],
                    np.round(
                        [
                            np.mean(
                                [
                                    s[mode][key] - s["original"][key]
                                    for s in data.values()
                                ]
                            )
                            for key in ["rgb", "edges"]
                        ],
                        4,
                    ),
                )
    sheet.save(OUT / "comparison.png")
    mobile = Image.new("RGB", (780, 1340), "#eff2f5")
    for col, source in enumerate([0, 1, 4]):
        mobile.paste(
            sheet.crop((source * 260, 0, source * 260 + 260, 1340)), (col * 260, 0)
        )
    mobile.save(OUT / "mobile.png")
    (ROOT / "docs/experimentos/eye-exposure.json").write_text(
        json.dumps(plan, indent=2) + "\n"
    )


if __name__ == "__main__":
    run()
