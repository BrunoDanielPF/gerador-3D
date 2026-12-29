"""Compare filtered GLBs to the anchored control in Godot."""

from pathlib import Path
import sys
import json
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_edge_audit import KEYS, HOME, ROOT, OUT, sha, measure, read, tile
from scripts.beta_wheel_review import godot
from private_studio.paint_package import update
from private_studio.surface_filter import filtered
from app.asset_attributes import load_paint_mesh

PROTECT = "--protect" in sys.argv
LABEL = "surface-protected" if PROTECT else "surface-filter"
DEST = HOME.parent / LABEL


def prepare():
    items = []
    src = DEST / "source"
    src.mkdir(parents=True, exist_ok=True)
    for k in KEYS:
        job = HOME / "jobs" / k
        path = job / "model.glb"
        if sha(path) != json.loads((OUT / k / "measure.json").read_text())["input"]:
            raise ValueError("Control changed")
        mesh = load_paint_mesh(path)
        anchor = load_paint_mesh(OUT / k / "anchored/model.glb")
        result = filtered(
            mesh,
            anchor.visual.material.baseColorTexture,
            job / "diagnostics/model-conflicts.png",
            protect=PROTECT,
        )
        stage = DEST / k
        stage.mkdir(exist_ok=True)
        update(
            job,
            stage,
            path.name,
            np.asarray(mesh.visual.material.baseColorTexture.convert("RGB")),
            result,
        )
        (src / (k + ".glb")).write_bytes((stage / path.name).read_bytes())
        items.append(dict(id=k, unlit=True))
        print(k, flush=True)
    (DEST / "sources.json").write_text(json.dumps(items))
    godot(DEST, "render_beta.gd", [], False)


def audit():
    result = {}
    for k in KEYS:
        images = [read(HOME, k), read(OUT, k + "-anchored"), read(DEST, k)]
        rows = []
        for v in range(8):
            row = measure(*(tile(im, v) for im in images))
            rows.append(row.pop("anchored"))
        result[k] = rows
    (ROOT / "docs/experimentos" / (LABEL + ".json")).write_text(
        json.dumps(result, indent=2) + "\n"
    )


if __name__ == "__main__":
    prepare()
    audit()
