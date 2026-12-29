"""Verify bounded changes against fixed input alignment in Godot."""

import json
from pathlib import Path
import shutil
import sys
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_cheek import OUT, ROOT, CASES
from scripts.beta_wheel_review import godot
from app.coherent_control import ANGLES
from app.regional_projection import grid, strength


def stats(ref, a, b):
    src = ref[:, :, 3] > 127
    one = a[:, :, 3] > 127
    two = b[:, :, 3] > 127
    origin, width = grid(src)
    center, span = grid(one)
    scale = span / width
    target = cv2.warpAffine(
        ref, np.column_stack((np.eye(2) * scale, center - origin * scale)), (768, 768)
    )
    alpha = target[:, :, 3] > 127
    common = cv2.erode(
        (alpha & one & two).astype("uint8"), np.ones((7, 7), "uint8")
    ).astype(bool)
    if common.sum() < 1000:
        raise ValueError("Missing surface")

    def measure(img, mask):
        rgb = img[:, :, :3].astype("f")
        wanted = target[:, :, :3].astype("f")
        return dict(
            iou=float((alpha & mask).sum() / (alpha | mask).sum()),
            rgb=float(abs(rgb - wanted)[common].mean()),
            edges=float(abs(strength(rgb) - strength(wanted))[common].mean()),
        )

    return dict(original=measure(a, one), adjusted=measure(b, two))


def run():
    report = json.loads((ROOT / "docs/experimentos/cheek-adaptive.json").read_text())
    src = OUT / "source"
    src.mkdir(exist_ok=True)
    items = []
    for k, d in report.items():
        for i, name in enumerate(d.get("levels", {})):
            for mode, path in [
                ("original", ROOT / "data/models" / CASES[k] / name),
                ("adaptive", OUT / (k + "-adaptive-" + name)),
            ]:
                tag = f"{k}-{mode}-{i}"
                shutil.copyfile(path, src / (tag + ".glb"))
                items.append(dict(id=tag, unlit=True))
    (OUT / "sources.json").write_text(json.dumps(items))
    godot(OUT, "render_beta.gd", [], False)
    result = {}
    board = Image.new("RGB", (918, 1280), "#e7edf4")
    draw = ImageDraw.Draw(board)
    for j, title in enumerate(["Referência", "Original", "Limite adaptativo"]):
        draw.text(
            (153 + j * 306, 33),
            title,
            anchor="mm",
            fill="#1b2839",
            font=ImageFont.truetype("arial.ttf", 22),
        )
    for k, d in report.items():
        for i, name in enumerate(d.get("levels", {})):
            frames = [
                np.array(
                    Image.open(OUT / f"renders/{k}-{mode}-{i}.png").convert("RGBA")
                )
                for mode in ["original", "adaptive"]
            ]
            views = result.setdefault(k, {})[name] = {}
            for j, r in enumerate(ANGLES):
                ref = np.array(
                    Image.open(
                        ROOT / "data/models" / CASES[k] / "references" / (r + ".png")
                    ).convert("RGBA")
                )
                x, y = j % 4 * 768, j // 4 * 768
                pair = [f[y : y + 768, x : x + 768] for f in frames]
                views[r] = stats(ref, *pair)
                if not i and j in (0, 1):
                    for col, frame in enumerate([ref, *pair]):
                        im = Image.fromarray(frame)
                        im = im.crop(im.getbbox())
                        im.thumbnail((296, 296))
                        board.paste(
                            im,
                            (
                                153 + 306 * col - im.width // 2,
                                212
                                + 604 * list(CASES).index(k)
                                + 302 * j
                                - im.height // 2,
                            ),
                            im,
                        )
            print(
                k,
                i,
                {
                    key: round(
                        np.mean(
                            [
                                v["adjusted"][key] - v["original"][key]
                                for v in views.values()
                            ]
                        ),
                        6,
                    )
                    for key in ["iou", "rgb", "edges"]
                },
            )
    board.save(OUT / "godot.png")
    (ROOT / "docs/experimentos/cheek-godot.json").write_text(
        json.dumps(result, indent=2) + "\n"
    )


if __name__ == "__main__":
    run()
