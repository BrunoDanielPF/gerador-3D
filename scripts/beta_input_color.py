"""Measure color against the actual supplied sheet on common interiors only."""

import sys
import json
from pathlib import Path
import numpy as np
from PIL import Image
import cv2

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_depth_edges import HOME, ROOT, KEYS, OUT, MODES, views, read
from scripts.beta_manifest import pack


def input_tile(sheet, ref, i):
    x, y = i % 4 * 512, i // 4 * 608
    mask = ref[:, :, 3] > 127
    yy, xx = np.where(mask)
    w, h = int(np.ptp(xx)) + 1, int(np.ptp(yy)) + 1
    scale = 450 / max(w, h)
    a, b = round(w * scale), round(h * scale)
    u, v = x + 256 - a // 2, y + 256 - b // 2
    patch = sheet.crop((u, v, u + a, v + b)).resize((w, h), Image.Resampling.LANCZOS)
    result = np.zeros_like(ref[:, :, :3])
    result[yy.min() : yy.max() + 1, xx.min() : xx.max() + 1] = np.asarray(patch)
    return result


def main():
    report = {}
    for k in KEYS:
        atlas = read(HOME, k)
        sheet = Image.open(HOME / "jobs" / k / "source.png").convert("RGB")
        if not np.array_equal(pack(Image.fromarray(atlas)), sheet):
            raise ValueError("Sheet mismatch")
        controls = {m: views(read(OUT, k + "-" + m)) for m in MODES}
        rows = []
        for i, ref in enumerate(views(atlas)):
            source = input_tile(sheet, ref, i)
            valid = ref[:, :, 3] > 245
            for images in controls.values():
                valid &= images[i][:, :, 3] > 245
            valid = cv2.erode(valid.astype("uint8"), np.ones((9, 9), "uint8")) > 0
            if valid.sum() < 100:
                raise ValueError("Insufficient overlap")

            def error(a, b):
                return round(
                    float(np.abs(a[valid, :3].astype(float) - b[valid, :3]).mean()), 5
                )

            row = dict(input_difference=error(ref, source))
            for method, images in controls.items():
                row[method] = [error(images[i], ref), error(images[i], source)]
            rows.append(row)
        report[k] = rows
        print(
            k,
            np.mean([r["input_difference"] for r in rows]),
            np.mean([[r[m] for m in MODES] for r in rows], axis=0).round(2),
        )
    (ROOT / "docs/experimentos/input-color.json").write_text(
        json.dumps(report, indent=2) + "\n"
    )


if __name__ == "__main__":
    main()
