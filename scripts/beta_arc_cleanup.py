"""Compare removal of redundant marks with a single interpolated stroke."""

from pathlib import Path
import sys
import json
import shutil
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_eye_placement import (
    CASES,
    ROOT,
    load_paint_mesh,
    align,
    detect,
    references,
    depths_for,
    place,
    update,
)
from scripts.beta_wheel_review import godot
from private_studio.arc_cleanup import cleanup
from private_studio.eye_rays import tracks, surface

OUT = ROOT / "data/experiments/arc-cleanup"


def run():
    src = OUT / "source"
    src.mkdir(exist_ok=True, parents=True)
    records = {}
    items = []
    for k, name in CASES.items():
        folder = ROOT / "data/models" / name
        refs = references(folder)
        group = detect(refs)
        record = records[k] = {}
        master = None
        for i, file in enumerate(["model.glb", "model-lod1.glb", "model-lod2.glb"]):
            mesh = load_paint_mesh(folder / file)
            if not i:
                t = {}
                cameras = align(mesh, folder, 512, transforms=t)
            matrices = {r: c[0] for r, c in cameras.items()}
            cleaned = cleanup(mesh, group, matrices["front"], t["front"], master)
            if not cleaned:
                record[file] = None
                print(k, file, "skip", flush=True)
                continue
            variants, info, mid, strokes = cleaned
            if not i:
                master = strokes
            depths = depths_for(mesh, matrices)
            targets = tracks(group, t)
            anchored = [surface(a, matrices, depths, robust=True)[0] for a in targets]
            print(k, file, np.round(info, 1), flush=True)
            variants.update(
                place(
                    mesh,
                    variants.pop("clean"),
                    refs,
                    group["front"],
                    matrices,
                    depths,
                    t,
                    dict(mid=mid, anchored=anchored),
                )
            )
            old = np.array(mesh.visual.material.baseColorTexture.convert("RGB"))
            record[file] = dict(centers=info, changed={})
            for mode in ["original", *variants]:
                stage = folder
                if mode != "original":
                    stage = OUT / k / mode
                    stage.mkdir(exist_ok=True, parents=True)
                    update(folder, stage, file, old, variants[mode])
                    record[file]["changed"][mode] = int(
                        np.any(old != np.array(variants[mode]), axis=2).sum()
                    )
                tag = f"{k}-{mode}-{i}"
                shutil.copyfile(stage / file, src / (tag + ".glb"))
                items.append(dict(id=tag, unlit=True))
    (OUT / "sources.json").write_text(json.dumps(items))
    (OUT / "plan.json").write_text(json.dumps(records))
    if items:
        godot(OUT, "render_beta.gd", [], False)


if __name__ == "__main__":
    run()
