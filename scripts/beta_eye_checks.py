"""Reject a candidate across all levels on any unsupported view or facial regression."""

from pathlib import Path
import sys
import json
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_eye_sheet import OUT, ROOT, HOME, MODES, views, read, locate, measure


def check(whole, regions):
    for rows, n, tol in [(whole, 8, [0.05, 0.006]), (regions, 4, [0.25, 0.006])]:
        if len(rows) != n:
            return False
        delta = np.array([np.subtract(r["anchored"], r["original"])[:2] for r in rows])
        if delta.shape != (n, 2) or not np.isfinite(delta).all():
            return False
        if (delta > tol).any() or (delta.mean(0) >= 0).any():
            return False
    return True


def audit():
    folder = ROOT / "docs/experimentos"
    report = json.loads((folder / "eye-sheet.json").read_text())
    result = {}
    hits = [k for k, v in report.items() if any(v)]
    board = Image.new("RGB", (720, 50 + 220 * len(hits)), "white")
    draw = ImageDraw.Draw(board)
    draw.rectangle((0, 0, 720, 49), fill="#173449")
    for j, title in enumerate(["Referência", "Original", "Ajuste local"]):
        draw.text(
            (120 + 240 * j, 24),
            title,
            anchor="mm",
            fill="white",
            font=ImageFont.truetype("arial.ttf", 23),
        )
    blend = board.copy()
    for n, k in enumerate(hits):
        ref = views(read(HOME, k))
        regions = locate(ref)
        result[k] = {m: [] for m in MODES}
        for i, r in enumerate(report[k]):
            if not r or not regions:
                continue
            base = views(read(OUT, f"{k}-{i}-base"))
            for mode in MODES:
                after = views(read(OUT, f"{k}-{i}-{mode}"))
                scores = []
                for view, center, wh, x, w in regions:
                    for j, p, size in [(view, center, wh), (0, x, w)]:
                        left, t = np.maximum(0, (p - size * 0.76).astype(int))
                        h, b = np.minimum(768, (p + size * 0.76).astype(int))
                        scores.append(
                            measure(
                                ref[j][t:b, left:h],
                                base[j][t:b, left:h],
                                after[j][t:b, left:h],
                            )
                        )
                result[k][mode].append(
                    dict(regions=scores, passed=check(r[mode]["views"], scores))
                )
                if i == 0 and mode in ("mapped", "blend"):
                    x, y = regions[1][1].astype(int)
                    margin = int(max(regions[1][2]) * 1.1)
                    for j, frame in enumerate((ref, base, after)):
                        pic = Image.fromarray(
                            frame[1][y - margin : y + margin, x - margin : x + margin]
                        ).resize((216, 216), Image.Resampling.LANCZOS)
                        (board if mode == "mapped" else blend).paste(
                            pic, (12 + 240 * j, 52 + 220 * n), pic
                        )
        result[k]["eligible"] = [
            m
            for m in MODES
            if len(result[k][m]) == 3 and all(row["passed"] for row in result[k][m])
        ]
        print(k, result[k]["eligible"])
    board.save(OUT / "detail.png")
    blend.save(OUT / "blend.png")
    (folder / "eye-checks.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    audit()
