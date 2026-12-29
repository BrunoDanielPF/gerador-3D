"""Independent reference annotations in the 768 px Godot renders, never used for generation."""

import sys
import json
from pathlib import Path
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_eye_band import (
    HOME,
    ROOT,
    OUT,
    MODES,
    folder,
    views,
    read,
    input_brightness,
)
from app.regional_projection import grid

ANGLES = (0, 1, 7, 2, 6)
# Center of visible eye group and its approximate mark height. Exclude helmet eyes.
ANNOTATIONS = {
    "Barbarian": [
        (386, 317, 20),
        (384, 317, 20),
        (386, 316, 20),
        (381, 322, 20),
        (386, 320, 20),
    ],
    "Mage": [
        (370, 375, 18),
        (351, 375, 17),
        (399, 377, 18),
        (317, 370, 16),
        (450, 374, 15),
    ],
    "Knight": [
        (377, 319, 19),
        (413, 322, 19),
        (345, 323, 19),
        (431, 329, 19),
        (336, 330, 20),
    ],
    "Rogue": [
        (468, 296, 23),
        (423, 303, 22),
        (464, 287, 22),
        (354, 308, 22),
        (413, 285, 23),
    ],
}


def align(ref, other):
    center, w = grid(ref[:, :, 3] > 180)
    origin, s = grid(other[:, :, 3] > 180)
    return cv2.warpAffine(
        other,
        np.column_stack([np.eye(2) * w / s, center - origin * w / s]),
        ref.shape[:2][::-1],
    )


def local(frame, box):
    x, y, h = box
    return frame[y - h : y + h, x - 4 * h : x + 4 * h]


def scores(ref, candidate, box):
    def dark(im):
        return (im[:, :, 3] > 220) & (im[:, :, :3].max(2) < 55)

    a, b = [dark(local(im, box)) for im in (ref, candidate)]
    if not a.any():
        raise ValueError("Missing eye label")
    return [
        round(float((a & b).sum() / (a | b).sum()), 5),
        int((b & ~a).sum()),
        int((a & ~b).sum()),
    ]


def audit():
    results = {}
    panels = {}
    for k, boxes in ANNOTATIONS.items():
        key = "kaykit__" + k
        target = [input_brightness(im) for im in views(read(HOME, key))]
        for level in range(3):
            tag = f"{key}-{level}"
            images = [
                views(read(folder(tag) if mode in MODES[:2] else OUT, tag + "-" + mode))
                for mode in MODES
            ]
            results[tag] = {}
            for angle, box in zip(ANGLES, boxes, strict=True):
                ref = target[angle]
                candidates = [align(ref, ims[angle]) for ims in images]
                results[tag][str(angle)] = [scores(ref, v, box) for v in candidates]
                if level == 0:
                    panels.setdefault(angle, []).append((box, [ref, *candidates]))
    (ROOT / "docs/experimentos/eye-angles.json").write_text(
        json.dumps(results, indent=2) + "\n"
    )
    for angle, rows in panels.items():
        panel = Image.new("RGB", (1100, 720), "white")
        draw = ImageDraw.Draw(panel)
        draw.rectangle((0, 0, 1100, 56), fill="#142f41")
        for x, label in enumerate(
            ["Referência", "Oito vistas", "Rosto inteiro", "Olhos", "Faixa ocular"]
        ):
            draw.text(
                (110 + x * 220, 27),
                label,
                fill="white",
                anchor="mm",
                font=ImageFont.truetype("arial.ttf", 23),
            )
        for y, ((cx, cy, h), row) in enumerate(rows):
            for x, frame in enumerate(row):
                im = (
                    Image.fromarray(frame)
                    .crop((cx - 4 * h, cy - 3 * h, cx + 4 * h, cy + 3 * h))
                    .resize((216, 162), Image.Resampling.LANCZOS)
                )
                panel.paste(im, (2 + 220 * x, 58 + 165 * y), im)
        panel.save(OUT / f"eyes-{angle}.png")


if __name__ == "__main__":
    audit()
