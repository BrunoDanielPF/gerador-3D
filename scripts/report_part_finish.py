"""Validate the serialized poses at 800px and package diagnostic comparisons."""

from study_part_finish import (
    cases,
    run,
    output,
    meta,
    source,
    mesh,
    known_cameras,
    joined,
)
from report_projection import ROOT
from report_part_geometry import render
from app.regional_projection import grid
from study_volumes import color, run as controls
import cv2
import trimesh
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import json
import zipfile

docs = ROOT / "docs/images/part-finish"


def evaluate(k, level):
    folder = source(k)
    path = run / (k + str(level))
    file = meta(folder)["lods"][level]["file"]
    base = mesh(output / k, file)
    cameras = known_cameras(base)
    baseline = render(base, cameras, False)
    report = json.loads((path / "report.json").read_text())
    if report.get("control"):
        assert (path / "static.glb").read_bytes() == (output / k / file).read_bytes()
        result = baseline
    else:
        parts = trimesh.load(path / "motion.glb", force="scene", process=False).geometry
        assert set(parts) == set(report["rig"]) | {"Body"}
        result = render(joined(parts), cameras, False)
        previous = trimesh.load(controls / k / file, force="scene", process=False)
        volume = trimesh.util.concatenate(
            [
                trimesh.Trimesh(m.vertices, m.faces, process=False)
                for m in previous.geometry.values()
            ]
        )
        outlines = render(volume, cameras, True)
        for role in cameras:
            assert np.array_equal(
                outlines[role][:, :, 3] > 0.5, result[role][:, :, 3] > 0.5
            ), (k, level, role)
    stats = {}
    panels = []
    for role, before in baseline.items():
        after = result[role]
        c, w = grid(before[:, :, 3] > 0.5)
        with Image.open(folder / "references" / (role + ".png")) as im:
            src = np.array(im.convert("RGBA"))
        center, width = grid(src[:, :, 3] > 127)
        ref = cv2.warpAffine(
            src,
            np.column_stack((np.eye(2) * w / width, c - center * w / width)),
            (800, 800),
        )
        mask = (before[:, :, 3] > 0.5) & (ref[:, :, 3] > 180)
        valid = cv2.erode(mask.astype("uint8"), np.ones((5, 5), "uint8")) > 0

        def score(frame):
            return float(np.abs(255 * frame[valid, :3] - ref[valid, :3]).mean())

        stats[role] = [
            score(before),
            score(after),
            int(np.count_nonzero((before[:, :, 3] > 0.5) ^ (after[:, :, 3] > 0.5))),
        ]
        if level:
            continue
        seg = ref.copy()
        if not report.get("control"):
            labels = json.loads((path / "labels.json").read_text())
            with Image.open(path / (role + ".png")) as im:
                labels_map = np.array(im.resize((800, 800), Image.Resampling.NEAREST))
            for number, name in labels.items():
                if name == "body":
                    continue
                sel = labels_map == int(number)
                seg[sel, :3] = np.array(color(name)) * 0.74 + seg[sel, :3] * 0.26
        imgs = [Image.fromarray(ref), Image.fromarray(seg)] + [
            Image.fromarray(np.uint8(np.clip(f * 255, 0, 255))) for f in (before, after)
        ]
        x, y, u, v = imgs[-1].getbbox()
        if report.get("control"):
            box = (x - 10, y - 10, u + 10, v + 10)
        else:
            yy, xx = np.where(before[y : y + int(0.29 * (v - y)), :, 3] > 0.5)
            mid = (int(xx.max()) + int(xx.min())) // 2
            radius = max(int(0.25 * (v - y)), int(0.55 * np.ptp(xx)))
            box = (mid - radius, y - 14, mid + radius, y + int(1.58 * radius))
        panels.append([img.crop(box) for img in imgs])
    (path / "evaluation.json").write_text(json.dumps(stats, indent=2))
    values = np.array(list(stats.values()))
    print(
        k,
        level,
        values.mean(0).round(4),
        round(float((values[:, 1] - values[:, 0]).max()), 4),
        int(values[:, 2].sum()),
        flush=True,
    )
    assert np.all(values[:, 1] <= values[:, 0])
    return panels


def board(rows, file):
    w, h = 320, 258
    board = Image.new("RGB", (w * 4, h * len(rows) + 50), "#142333")
    draw = ImageDraw.Draw(board)
    for i, title in enumerate(
        ["Referência", "Máscaras", "Pintura anterior", "Peças pintadas"]
    ):
        draw.text(
            (i * w + w // 2, 25),
            title,
            font=ImageFont.truetype("arialbd.ttf", 22),
            anchor="mm",
            fill="white",
        )
    for j, row in enumerate(rows):
        for i, tile in enumerate(row):
            ratio = min((w - 5) / tile.width, (h - 5) / tile.height)
            tile = tile.resize(
                (round(ratio * tile.width), round(ratio * tile.height)),
                Image.Resampling.LANCZOS,
            )
            board.paste(
                tile,
                (i * w + (w - tile.width) // 2, 50 + j * h + (h - tile.height) // 2),
                tile,
            )
    board.save(docs / file)


if __name__ == "__main__":
    docs.mkdir(exist_ok=True, parents=True)
    rows = []
    for k in cases:
        panel = evaluate(k, 0)
        board(panel, k + ".png")
        rows.append(panel[0])
        for level in (1, 2):
            evaluate(k, level)
    board(rows, "compare.png")
    with zipfile.ZipFile(run / "results.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for k in cases:
            for level in range(3):
                for p in (run / (k + str(level))).iterdir():
                    if p.suffix in (".glb", ".png", ".json"):
                        z.write(p, p.relative_to(run))
