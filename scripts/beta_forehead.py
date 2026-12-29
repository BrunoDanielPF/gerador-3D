"""Test an eye-relative patch where reference paint is locally uniform."""

from pathlib import Path
import sys
import json
import numpy as np
import cv2

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_surface_consensus import (
    OUT,
    PRIOR,
    ROOT,
    CASES,
    load_paint_mesh,
    align,
    godot,
    update,
)
from private_studio.eye_volume import deform
from private_studio.drawn_eyes import detect, references
from private_studio.surface_consensus import forehead


def run():
    plans = json.loads((PRIOR / "plan.json").read_text())
    previous = json.loads((PRIOR.parent / "eye-exposure" / "plan.json").read_text())
    stats = {}
    stage = OUT / "forehead"
    src = stage / "source"
    src.mkdir(exist_ok=True, parents=True)
    items = []
    for k, name in CASES.items():
        if "skip" in plans[k]:
            continue
        folder = ROOT / "data/models" / name
        group = detect(references(folder))
        anchors = deform(
            np.array(previous[k]["options"]["guarded"]["anchors"]),
            plans[k]["plan"],
            plans[k]["gain"],
        )
        for i in range(3):
            key = f"{k}-{i}"
            origin = OUT / "source" / (key + "-baseline.glb")
            mesh = load_paint_mesh(origin)
            t = {}
            camera = align(mesh, folder, 512, transforms=t)["front"][0]
            eyes = np.array([f["center"] for f in group["front"]])
            clean = load_paint_mesh(PRIOR / "source" / f"{k}-joint-clean-{i}.glb")
            base = np.array(mesh.visual.material.baseColorTexture.convert("RGB"))
            protect = np.any(
                np.array(clean.visual.material.baseColorTexture.convert("RGB")) != base,
                axis=2,
            )
            guard = cv2.dilate(protect.astype("uint8"), np.ones((9, 9), "uint8")) > 0
            tex = forehead(
                mesh, camera, references(folder)["front"], anchors, eyes, guard[::-1]
            )
            if tex is None:
                stats[key] = None
                print(key, "skip", flush=True)
                continue
            changed = np.any(np.array(tex) != base, axis=2)
            if (changed & guard).any():
                raise ValueError("Eye changed")
            stats[key] = int(changed.sum())
            print(key, stats[key], flush=True)
            update(origin.parent, stage, origin.name, base, tex)
            (stage / origin.name).replace(src / (key + ".glb"))
            items.append(dict(id=key, unlit=True))
    (stage / "stats.json").write_text(json.dumps(stats))
    (stage / "sources.json").write_text(json.dumps(items))
    if items:
        godot(stage, "render_beta.gd", [], False)


if __name__ == "__main__":
    run()
