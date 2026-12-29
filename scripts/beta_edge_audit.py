"""Measure false and missing edges separately on fixed Godot render pairs."""

from pathlib import Path
import json
import sys
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_material_strips import KEYS, OUT, HOME, ROOT, read, tile, sha


def measure(ref, original, repaired):
    if not np.array_equal(original[:, :, 3], repaired[:, :, 3]):
        raise ValueError("Silhouette changed")
    common = (ref[:, :, 3] > 180) & (original[:, :, 3] > 180)
    valid = cv2.erode(common.astype("uint8"), np.ones((7, 7), "uint8")) > 0
    if valid.sum() < 100:
        raise ValueError("Missing overlap")

    def edge(im):
        return (cv2.Canny(cv2.cvtColor(im, cv2.COLOR_RGBA2GRAY), 35, 75) > 0) & valid

    def far(mask):
        return cv2.distanceTransform((~mask).astype("uint8"), cv2.DIST_L2, 5) > 3

    target = edge(ref)
    unknown = far(target)

    def metrics(im):
        e = edge(im)
        false = int((e & unknown).sum())
        missing = int((target & far(e)).sum())
        error = float(np.abs(im[:, :, :3].astype("f") - ref[:, :, :3])[valid].mean())
        drift = (false / max(int(e.sum()), 1) + missing / max(int(target.sum()), 1)) / 2
        return [round(error, 5), round(drift, 6), int(e.sum()), false, missing]

    return dict(
        area=int(valid.sum()),
        reference=int(target.sum()),
        original=metrics(original),
        anchored=metrics(repaired),
    )


def audit():
    result = {}
    board = Image.new("RGB", (660, 44 + 190 * len(KEYS)), "white")
    draw = ImageDraw.Draw(board)
    draw.rectangle((0, 0, 660, 44), fill="#193247")
    for j, title in enumerate(["Entrada", "Original", "Preenchimento"]):
        draw.text(
            (110 + 220 * j, 22),
            title,
            font=ImageFont.load_default(19),
            anchor="mm",
            fill="white",
        )
    for i, k in enumerate(KEYS):
        expected = json.loads((OUT / k / "measure.json").read_text())["input"]
        if expected != sha(HOME / "review/source" / (k + ".glb")) or expected != sha(
            HOME / "jobs" / k / "model.glb"
        ):
            raise ValueError("Control changed")
        if sha(OUT / "source" / (k + "-anchored.glb")) != sha(
            OUT / k / "anchored/model.glb"
        ):
            raise ValueError("Candidate changed")
        images = [read(HOME, k), read(HOME / "review", k), read(OUT, k + "-anchored")]
        result[k] = [measure(*(tile(im, v) for im in images)) for v in range(8)]
        for j, im in enumerate(images):
            pic = Image.fromarray(tile(im, 1))
            pic = pic.crop(pic.getchannel("A").getbbox())
            pic.thumbnail((214, 182), Image.Resampling.LANCZOS)
            board.paste(
                pic,
                (110 + 220 * j - pic.width // 2, 139 + 190 * i - pic.height // 2),
                pic,
            )
    board.save(OUT / "edge-audit.png")
    (ROOT / "docs/experimentos/edge-audit.json").write_text(
        json.dumps(result, indent=2) + "\n"
    )
    for k, rows in result.items():
        changes = np.array([r["anchored"] for r in rows]) - np.array(
            [r["original"] for r in rows]
        )
        print(k, *np.round(changes.mean(0)[:2], 5), *changes.sum(0)[3:].astype(int))


if __name__ == "__main__":
    audit()
