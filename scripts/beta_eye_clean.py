"""Prepare control textures without eye strokes for evaluating single placement."""

from pathlib import Path
import sys
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_drawn_eyes import (
    CASES,
    ROOT,
    OUT as BASE,
    load_paint_mesh,
    detect,
    references,
    parallel_cameras,
    project,
    remove,
)
from private_studio.silhouette import align

OUT = BASE.parent / "eye-placement"


def run():
    OUT.mkdir(exist_ok=True, parents=True)
    for k, ident in CASES.items():
        folder = ROOT / "data/models" / ident
        group = detect(references(folder))
        if not group:
            continue
        print(k, flush=True)
        mesh = load_paint_mesh(folder / "model.glb")
        transforms = {}
        cameras = parallel_cameras(
            mesh, folder, fitted=align(mesh, folder, 512, transforms=transforms)
        )
        for role, items in group.items():
            scale, offset = transforms[role]
            boxes = np.array([i["box"] for i in items]) * scale
            boxes[:, :2] += offset
            im, pose, matrix = cameras[role]
            cameras[role] = (remove(im, boxes), pose, matrix)
        conflict = np.array(
            Image.open(folder / "diagnostics/model-conflicts.png").convert("RGB")
        )
        variants, _ = project(mesh, cameras, conflict, spread=True, retain_mask=True)
        old = mesh.visual.material.baseColorTexture.convert("RGB")
        Image.composite(old, variants["spread"], variants["isolated"]).save(
            OUT / (k + "-clean.png")
        )


if __name__ == "__main__":
    run()
