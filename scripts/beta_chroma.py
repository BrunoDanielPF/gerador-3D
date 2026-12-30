"""Compare color bounds on previously observed surfaces and on gaps."""

import sys
import json
from pathlib import Path
import cv2

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_flow import ROOT, HOME, CASES, evaluate, load_paint_mesh
from private_studio.chroma import variants
from private_studio.silhouette import align
from app.texturing import SurfaceRenderer

OUT = ROOT / "data/experiments/chroma"


def evaluate_case(folder):
    mesh = load_paint_mesh(folder / "model.glb")
    images, stats = variants(
        folder, "model", mesh.visual.material.baseColorTexture.convert("RGB")
    )
    cameras = align(mesh, folder, 512)
    renderer = SurfaceRenderer(mesh, uv_pass=True)
    try:
        pairs = {
            k: (renderer.render(m, 512, positions=True), ref)
            for k, (m, ref) in cameras.items()
        }
    finally:
        renderer.close()
    stats["errors"] = evaluate(images, pairs)
    return stats


def run():
    cv2.setNumThreads(2)
    OUT.mkdir(parents=True, exist_ok=True)
    results = {}
    for c in CASES:
        key = c["id"]
        row = evaluate_case(HOME / key)
        results[key] = dict(category=c["category"], **row)
        print(len(results), key, row["observed"], row["gaps"], flush=True)
        (OUT / "metrics.json").write_text(json.dumps(results))
    entries = [json.dumps(k) + ": " + json.dumps(row) for k, row in results.items()]
    (ROOT / "docs/experimentos/chroma.json").write_text(
        "{\n" + ",\n".join(entries) + "\n}\n"
    )


if __name__ == "__main__":
    run()
