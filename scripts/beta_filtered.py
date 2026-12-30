"""Repaint all eight controls and independently render any promoted repair."""

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_origin_replay import replay
from scripts.beta_footprint import ROOT, PRIOR, IDS, update, godot, evaluate, ANGLES
from private_studio.paint import proposals
from private_studio.reserve import improved

OUT = ROOT / "data/experiments/filtered"


def run():
    src = OUT / "source"
    src.mkdir(exist_ok=True, parents=True)
    report = {}
    for key in IDS:
        folder = PRIOR / "replay" / key
        if not (folder / "diagnostics/model-paint-origin.png").exists():
            replay(key)
        stats, images = proposals(folder, "model")
        scores = stats["scores"]
        chosen = stats["selected"]
        row = report[key] = dict(selected=chosen, scores=scores)
        print(key, chosen, flush=True)
        if "filtered" in images:
            row["orthographic"] = stats.get("filtered_orthographic")
            chosen = "filtered"
            assert improved(dict(scores, tracked=scores[chosen]))
            modes = ["anchored", "original", "tracked", "filtered"]
            items = []
            for mode in modes:
                label = key + "-" + mode
                update(
                    folder,
                    OUT,
                    "model.glb",
                    np.asarray(images["original"]),
                    images[mode],
                )
                (OUT / "model.glb").replace(src / (label + ".glb"))
                items.append(dict(id=label, unlit=True))
            (OUT / "sources.json").write_text(json.dumps(items))
            godot(OUT, "render_beta.gd", [], False, force_draw=True)
            frames = [
                np.asarray(
                    Image.open(OUT / f"renders/{key}-{mode}.png").convert("RGBA")
                )
                for mode in modes
            ]
            row["views"] = {}
            for i, role in enumerate(ANGLES):
                x, y = i % 4 * 768, i // 4 * 768
                crops = [a[y : y + 768, x : x + 768] for a in frames]
                with Image.open(folder / f"references/{role}.png") as f:
                    _, _, _, measured = evaluate(np.array(f.convert("RGBA")), crops)
                row["views"][role] = dict(zip(modes, measured))
        (ROOT / "docs/experimentos/filtered.json").write_text(
            json.dumps(report, indent=2) + "\n"
        )


if __name__ == "__main__":
    run()
