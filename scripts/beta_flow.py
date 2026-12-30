"""Fixed four-view transfer evaluated on four unused diagonals and source views."""

import sys
import json
from pathlib import Path
import numpy as np
import cv2

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.asset_attributes import load_paint_mesh
from private_studio.flow_paint import trial, draw
from app.regional_projection import strength

ROOT = Path(__file__).resolve().parents[1]
HOME = ROOT / "data/experiments/beta-v1/jobs"
OUT = ROOT / "data/experiments/flow"
CASES = json.loads((ROOT / "docs/beta-v1.json").read_text(encoding="utf8"))["cases"]


def evaluate(textures, pairs):
    report = {}
    for role, (uv, ref) in pairs.items():
        valid = (uv[:, :, 3] > 0.5) & (ref[:, :, 3] > 200)
        mask = cv2.erode(valid.astype("uint8"), np.ones((7, 7), "uint8")) > 0
        if mask.sum() < 100:
            raise ValueError("Insufficient overlap")
        target = ref[:, :, :3].astype("f")
        edges = strength(target)
        row = report[role] = {}
        for key, tex in textures.items():
            pic = draw(np.asarray(tex)[::-1], uv).astype("f")
            row[key] = [
                round(float(abs(target - pic)[mask].mean()), 5),
                round(float(abs(strength(pic) - edges)[mask].mean()), 5),
            ]
    return report


def run():
    cv2.setNumThreads(2)
    OUT.mkdir(parents=True, exist_ok=True)
    results = {}
    for i, c in enumerate(CASES):
        key = c["id"]
        folder = HOME / key
        textures, votes, pairs = trial(load_paint_mesh(folder / "model.glb"), folder)
        results[key] = dict(
            category=c["category"], votes=votes, errors=evaluate(textures, pairs)
        )
        (OUT / "metrics.json").write_text(json.dumps(results))
        print(i + 1, key, flush=True)
    save(results)


def save(results):
    entries = [json.dumps(key) + ": " + json.dumps(row) for key, row in results.items()]
    (ROOT / "docs/experimentos/flow.json").write_text(
        "{\n" + ",\n".join(entries) + "\n}\n"
    )


if __name__ == "__main__":
    run()
