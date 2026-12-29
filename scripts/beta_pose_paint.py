"""Repaint illustrations with cameras fitted without any color samples."""

import json
from pathlib import Path
import sys
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_alpha_pose import (
    CASES,
    ROOT,
    REPORT,
    OUT,
    load_paint_mesh,
    align,
    calibrate,
)
from private_studio.paint_package import update
from private_studio.diagonal_fill import parallel_cameras, project


def run():
    OUT.mkdir(parents=True, exist_ok=True)
    for k, name in CASES.items():
        folder = ROOT / "data/models" / name
        mesh = load_paint_mesh(folder / "model.glb")
        base = align(mesh, folder, 512)
        fit, stats = calibrate(mesh, base)
        old = mesh.visual.material.baseColorTexture.convert("RGB")
        controls = (
            json.loads((REPORT / "alpha-pose.json").read_text())
            if (REPORT / "alpha-pose.json").exists()
            else None
        )
        if controls:
            assert stats == controls["illustrations"][k]["views"]
        conflict = np.array(
            Image.open(folder / "diagnostics/model-conflicts.png").convert("RGB")
        )
        for mode, cams in [("fit", fit), ("base", base)]:
            if mode == "base" and k != "chest":
                continue
            print(k, mode, flush=True)
            variants, _ = project(
                mesh,
                parallel_cameras(mesh, folder, fitted=cams),
                conflict,
                spread=True,
                retain_mask=True,
            )
            new = Image.composite(old, variants["spread"], variants["isolated"])
            dest = OUT / k / mode
            dest.mkdir(parents=True, exist_ok=True)
            update(folder, dest, "model.glb", np.array(old), new)


if __name__ == "__main__":
    run()
