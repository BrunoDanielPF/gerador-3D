"""Check exact silhouette, collateral changes and reference fidelity in Godot."""

from pathlib import Path
import sys
import json
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_arc_cleanup import ROOT, CASES, OUT, detect, references
from app.regional_projection import grid, strength
from app.coherent_control import ANGLES


def evaluate(ref, frames):
    shape = frames[0][:, :, 3]
    if any(not np.array_equal(f[:, :, 3], shape) for f in frames):
        raise ValueError("Geometry changed")
    origin, width = grid(ref[:, :, 3] > 127)
    center, span = grid(shape > 127)
    scale = span / width
    offset = center - origin * scale
    target = cv2.warpAffine(
        ref, np.column_stack((np.eye(2) * scale, offset)), (768, 768)
    )
    mask = (shape > 180) & (target[:, :, 3] > 180)
    valid = cv2.erode(mask.astype("uint8"), np.ones((7, 7), "uint8")).astype(bool)
    rgb = target[:, :, :3].astype("f")
    edges = strength(rgb)
    ink = (cv2.cvtColor(frames[0], cv2.COLOR_RGBA2GRAY) < 74) & (shape > 180)
    results = []
    for f in frames:
        values = f[:, :, :3].astype("f")
        results.append(
            dict(
                rgb=float(abs(rgb - values)[valid].mean()),
                edges=float(abs(edges - strength(values))[valid].mean()),
                changed=int(np.any(f != frames[0], axis=2).sum()),
                cleared=int((ink & (cv2.cvtColor(f, cv2.COLOR_RGBA2GRAY) > 110)).sum()),
            )
        )
    return target, scale, offset, results


def run():
    plan = json.loads((OUT / "plan.json").read_text())
    sheet = Image.new("RGB", (1500, 1040), "#f7f4ec")
    draw = ImageDraw.Draw(sheet)
    for i, label in enumerate(
        [
            "Referência",
            "Original",
            "Par central",
            "Par lateral",
            "Intermediário",
            "Ancorado",
        ]
    ):
        draw.text(
            (125 + 250 * i, 30),
            label,
            font=ImageFont.truetype("arial.ttf", 22),
            anchor="mm",
            fill="#15364f",
        )
    for k, files in plan.items():
        folder = ROOT / "data/models" / CASES[k]
        group = detect(references(folder))
        for i, (name, row) in enumerate(files.items()):
            if not row:
                continue
            modes = ["original", "central", "outer", "mid", "anchored"]
            frames = [
                np.array(Image.open(OUT / f"renders/{k}-{m}-{i}.png").convert("RGBA"))
                for m in modes
            ]
            row["scores"] = {}
            for j, role in enumerate(ANGLES):
                x, y = j % 4 * 768, j // 4 * 768
                ref = np.array(
                    Image.open(folder / "references" / (role + ".png")).convert("RGBA")
                )
                views = [f[y : y + 768, x : x + 768] for f in frames]
                target, scale, offset, scores = evaluate(ref, views)
                row["scores"][role] = dict(zip(modes, scores))
                if i == 0 and j < 3:
                    u, v = np.rint(
                        np.mean([m["center"] for m in group[role]], axis=0) * scale
                        + offset
                    ).astype(int)
                    for col, im in enumerate([target, *views]):
                        pic = (
                            Image.fromarray(im)
                            .crop((u - 126, v - 81, u + 126, v + 81))
                            .resize((246, 158))
                        )
                        sheet.paste(
                            pic,
                            (2 + 250 * col, 60 + list(CASES).index(k) * 490 + 161 * j),
                            pic,
                        )
            for m in modes[1:]:
                print(
                    k,
                    i,
                    m,
                    np.round(
                        [
                            np.mean(
                                [
                                    s[m][a] - s["original"][a]
                                    for s in row["scores"].values()
                                ]
                            )
                            for a in ["rgb", "edges"]
                        ],
                        5,
                    ),
                    [s[m]["changed"] for s in row["scores"].values()],
                )
    sheet.save(OUT / "comparison.png")
    (ROOT / "docs/experimentos/arc-cleanup.json").write_text(
        json.dumps(plan, indent=2) + "\n"
    )


if __name__ == "__main__":
    run()
