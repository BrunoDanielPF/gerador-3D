"""Select physical eye anchors on the master and check identical placements at all LODs."""

import json
from pathlib import Path
import sys
import shutil
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_arc_cleanup import (
    CASES,
    ROOT,
    OUT as PRIOR,
    load_paint_mesh,
    align,
    detect,
    references,
    depths_for,
    place,
    cleanup,
    update,
    godot,
)
from private_studio.eye_exposure import choose
from private_studio.drawn_eyes import render

OUT = PRIOR.parent / "eye-exposure"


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
                record["skip"] = file
                break
            variants, _, _, strokes = cleaned
            depths = depths_for(mesh, matrices)
            if not i:
                master = strokes
                _, a, b, _ = list(render(mesh, folder, group, fixed=(cameras, t)))[0]
                options = {
                    key: choose(group, refs, a, b, matrices, depths, t, flag)
                    for key, flag in [("global", False), ("local", True)]
                }
                options["guarded"] = choose(
                    group, refs, a, b, matrices, depths, t, True, True
                )
                record["options"] = options
                if not all(options.values()):
                    record["skip"] = "unconfirmed"
                    break
            clean = variants["clean"]
            colors = place(
                mesh,
                clean,
                refs,
                group["front"],
                matrices,
                depths,
                t,
                {key: value["anchors"] for key, value in options.items()},
            )
            old = np.array(mesh.visual.material.baseColorTexture.convert("RGB"))
            for mode, tex in dict(clean=clean, **colors).items():
                stage = OUT / k / mode
                stage.mkdir(exist_ok=True, parents=True)
                update(folder, stage, file, old, tex)
                tag = f"{k}-{mode}-{i}"
                shutil.copyfile(stage / file, src / (tag + ".glb"))
                items.append(dict(id=tag, unlit=True))
            print(k, file, flush=True)
    (OUT / "sources.json").write_text(json.dumps(items))
    (OUT / "plan.json").write_text(json.dumps(records))
    if items:
        godot(OUT, "render_beta.gd", [], False)


if __name__ == "__main__":
    run()
