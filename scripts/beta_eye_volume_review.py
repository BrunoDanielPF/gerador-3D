"""Measure eye-center distances, silhouette and color with a shared reference alignment."""

import sys
from pathlib import Path
import json
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_eye_volume import OUT, PRIOR, ROOT, CASES, detect, references
from scripts.beta_arc_compare import evaluate, ANGLES
from private_studio.eye_exposure import strokes, center_error


def run():
    plan = json.loads((OUT / "plan.json").read_text())
    modes = ["guarded", "depth", "joint"]
    sheet = Image.new("RGB", (1000, 1040), "#eff2f5")
    draw = ImageDraw.Draw(sheet)
    for i, title in enumerate(
        ["Referência", "Pintura", "Profundidade", "Ajuste conjunto"]
    ):
        draw.text(
            (125 + i * 250, 24),
            title,
            font=ImageFont.truetype("arial.ttf", 22),
            anchor="mm",
            fill="#15364f",
        )
    for k, row in plan.items():
        if "skip" in row:
            continue
        refs = references(ROOT / "data/models" / CASES[k])
        group = detect(refs)
        for role in set(ANGLES) - refs.keys():
            with Image.open(
                ROOT / "data/models" / CASES[k] / "references" / (role + ".png")
            ) as src:
                refs[role] = np.array(src.convert("RGBA"))
        for level in range(3):
            frames = []
            for mode in modes:
                for paint in ["guarded", "clean"]:
                    path = (
                        PRIOR / f"renders/{k}-{paint}-{level}.png"
                        if mode == "guarded"
                        else OUT / f"renders/{k}-{mode}-{paint}-{level}.png"
                    )
                    frames.append(np.asarray(Image.open(path).convert("RGBA")))
            data = row[str(level)] = {}
            for j, role in enumerate(ANGLES):
                x, y = j % 4 * 768, j // 4 * 768
                pics = [a[y : y + 768, x : x + 768] for a in frames]
                ref, scale, offset, _ = evaluate(refs[role], [pics[0]])
                mask = ref[:, :, 3] > 180
                common = mask & np.logical_and.reduce([a[:, :, 3] > 180 for a in pics])
                valid = cv2.erode(
                    common.astype("uint8"), np.ones((7, 7), "uint8")
                ).astype(bool)
                expected = np.array(
                    [
                        np.asarray(f["center"]) * scale + offset
                        for f in group.get(role, [])
                    ]
                )
                data[role] = {}
                for mode, pic, clean in zip(modes, pics[::2], pics[1::2], strict=True):
                    if not np.array_equal(pic[:, :, 3], clean[:, :, 3]):
                        raise ValueError("mismatched control")
                    seen = strokes(clean, pic)
                    dist = center_error(expected, seen)
                    alpha = pic[:, :, 3] > 180
                    data[role][mode] = dict(
                        expected=len(expected),
                        seen=len(seen),
                        distance=dist,
                        iou=float((mask & alpha).sum() / (mask | alpha).sum()),
                        rgb=float(
                            np.mean(abs(ref[valid, :3].astype(float) - pic[valid, :3]))
                        ),
                    )
                if level == 0 and j < 3:
                    u, v = expected.mean(0).round().astype(int)
                    for col, pic in enumerate([ref, *pics[::2]]):
                        tile = (
                            Image.fromarray(pic)
                            .crop((u - 155, v - 90, u + 155, v + 115))
                            .resize((248, 164))
                        )
                        sheet.paste(
                            tile,
                            (col * 250 + 1, 50 + (list(CASES).index(k) * 3 + j) * 165),
                            tile,
                        )
    sheet.save(OUT / "comparison.png")
    (ROOT / "docs/experimentos/eye-volume.json").write_text(
        json.dumps(plan, indent=2) + "\n"
    )


if __name__ == "__main__":
    run()
