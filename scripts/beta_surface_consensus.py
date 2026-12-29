"""Repaint actual deformed GLBs, plus two controls without arc landmarks."""

from pathlib import Path
import sys
import json
import shutil
import numpy as np
import cv2

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_eye_volume import (
    OUT as PRIOR,
    ROOT,
    CASES,
    FILES,
    load_paint_mesh,
    align,
    godot,
)
from private_studio.paint_package import update
from private_studio.surface_consensus import repaint

OUT = PRIOR.parent / "surface-consensus"


def run():
    plans = json.loads((PRIOR / "plan.json").read_text())
    src = OUT / "source"
    src.mkdir(parents=True, exist_ok=True)
    items = []
    stats = {}
    for k, name in CASES.items():
        plan = plans[k].get("plan")
        folder = ROOT / "data/models" / name
        for i, file in enumerate(FILES):
            key = f"{k}-{i}"
            row = stats[key] = {}
            origin = (
                PRIOR / "source" / f"{k}-joint-guarded-{i}.glb"
                if plan
                else folder / file
            )
            mesh = load_paint_mesh(origin)
            base = np.asarray(mesh.visual.material.baseColorTexture.convert("RGB"))
            guard = np.zeros(base.shape[:2], bool)
            if plan:
                clean = load_paint_mesh(PRIOR / "source" / f"{k}-joint-clean-{i}.glb")
                mask = np.any(
                    np.asarray(clean.visual.material.baseColorTexture.convert("RGB"))
                    != base,
                    axis=2,
                )
                guard = cv2.dilate(mask.astype("uint8"), np.ones((9, 9), "uint8")) > 0
            cameras = align(mesh, folder, 512)
            proposals = repaint(mesh, cameras, guard[::-1], plan)
            for mode, tex in zip(["baseline", "tone", "repair"], [None, *proposals]):
                tag = f"{key}-{mode}"
                target = src / (tag + ".glb")
                if tex is None:
                    shutil.copyfile(origin, target)
                else:
                    changed = np.any(np.asarray(tex) != base, axis=2)
                    if (changed & guard).any():
                        raise ValueError("Stroke modified")
                    row[mode] = int(changed.sum())
                    update(origin.parent, OUT, origin.name, base, tex)
                    (OUT / origin.name).replace(target)
                items.append(dict(id=tag, unlit=True))
            print(key, row, flush=True)
    (OUT / "sources.json").write_text(json.dumps(items))
    (OUT / "stats.json").write_text(json.dumps(stats))
    godot(OUT, "render_beta.gd", [], False)


if __name__ == "__main__":
    run()
