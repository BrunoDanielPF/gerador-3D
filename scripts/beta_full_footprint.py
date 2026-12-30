"""Evaluate camera agreement on the whole fill, including unchanged fallback."""

import json
from pathlib import Path
import sys
from PIL import Image
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_footprint import PRIOR, ROOT, IDS, ANGLES
from app.asset_attributes import load_paint_mesh
from private_studio.paint import proposals
from private_studio.footprint import agreement, orthographic, accepted
from app.regional_projection import assess


def run():
    report = {}
    for key in IDS:
        folder = PRIOR / "replay" / key
        mesh = load_paint_mesh(folder / "model.glb")
        stats, variants = proposals(folder, "model")
        refs = {
            r: np.asarray(
                Image.open(folder / f"references/{r}.png")
                .convert("RGBA")
                .resize((512, 512))
            )
            for r in ANGLES
        }
        base = {k: variants[k] for k in ("original", "anchored")}
        base["filtered"], _ = agreement(
            mesh, refs, base["original"], variants.get("tracked", base["anchored"])
        )
        scores = assess(mesh, refs, base, {}, {})
        ortho = orthographic(mesh, folder, base)
        row = report[key] = {
            "perspective": accepted(scores),
            "parallel": accepted(ortho),
        }
        print(key, row, flush=True)
        for name, metrics in [("scores", scores), ("orthographic", ortho)]:
            row[name] = {k: v.tolist() for k, v in metrics.items()}
    (ROOT / "docs/experimentos/full-footprint.json").write_text(
        json.dumps(report, indent=2) + "\n"
    )


if __name__ == "__main__":
    run()
