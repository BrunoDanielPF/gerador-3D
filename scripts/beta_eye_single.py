"""One-source correction for all accepted pairs in the fixed sheet trial."""

from pathlib import Path
import sys
import json

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_eye_sheet import (
    OUT as SERIES,
    ROOT,
    HOME,
    load_paint_mesh,
    registered,
    locate,
    repair,
    update,
    godot,
    image_and_buffer,
)

MODE = "bounded" if "--bounded" in sys.argv else "single"
OUT = SERIES / MODE


def prepare():
    cases = json.loads((ROOT / "docs/experimentos/eye-sheet.json").read_text())
    items = []
    src = OUT / "source"
    src.mkdir(exist_ok=True, parents=True)
    for k, levels in cases.items():
        for i, r in enumerate(levels):
            if not r:
                continue
            name = ["model.glb", "model-lod1.glb", "model-lod2.glb"][i]
            job = HOME / "jobs" / k
            mesh = load_paint_mesh(job / name)
            frames = registered(mesh, job)
            eyes = locate(frames)
            if not eyes:
                raise ValueError(k)
            old = image_and_buffer(job / name)[0]
            im, n = repair(mesh, Image.fromarray(old), frames, eyes, MODE)
            stage = OUT / k
            stage.mkdir(exist_ok=True)
            update(job, stage, name, old, im)
            tag = f"{k}-{i}-{MODE}"
            (src / (tag + ".glb")).write_bytes((stage / name).read_bytes())
            items.append(dict(id=tag, unlit=True))
            print(tag, n, flush=True)
    (OUT / "sources.json").write_text(json.dumps(items))
    godot(OUT, "render_beta.gd", [], False)


if __name__ == "__main__":
    prepare()
