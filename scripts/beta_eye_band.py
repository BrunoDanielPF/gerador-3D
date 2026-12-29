"""Compare restricted eye painting on identical model surfaces in Godot."""

import sys
import json
import shutil
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_body_face import (
    HOME,
    ROOT,
    PRIOR,
    views,
    read,
    input_brightness,
    godot,
    measure,
    load_paint_mesh,
    parallel_cameras,
    update,
    regional_error,
)
from private_studio.eye_band import localize

OUT = HOME.parent / "eye-band"
MODES = ["body", "joint", "eyes", "band"]


def folder(tag):
    sources = [HOME.parent / name for name in ("body-face", "body-retained")]
    matches = [p for p in sources if (p / "source" / (tag + "-joint.glb")).exists()]
    if len(matches) != 1:
        raise ValueError(tag)
    return matches[0]


def prepare():
    records = json.loads((PRIOR / "plans.json").read_text())
    items = []
    src = OUT / "source"
    src.mkdir(parents=True, exist_ok=True)
    notes = {}
    for tag, row in records.items():
        if not row.get("modified"):
            continue
        key = tag.rsplit("-", 1)[0]
        base = folder(tag) / "source"
        filename = tag + "-body.glb"
        mesh = load_paint_mesh(base / filename)
        old = np.asarray(mesh.visual.material.baseColorTexture.convert("RGB"))
        joint = load_paint_mesh(base / (tag + "-joint.glb"))
        if not all(
            np.array_equal(a, b)
            for a, b in [
                (mesh.vertices, joint.vertices),
                (mesh.faces, joint.faces),
                (mesh.visual.uv, joint.visual.uv),
            ]
        ):
            raise ValueError("Different geometry or UV")
        cameras = parallel_cameras(mesh, HOME / "jobs" / key)
        modes, info = localize(
            mesh, cameras, row["region"], joint.visual.material.baseColorTexture
        )
        print(tag, info, flush=True)
        notes[tag] = info
        for label, image in modes.items():
            stage = OUT / label
            stage.mkdir(exist_ok=True)
            update(base, stage, filename, old, image)
            shutil.copyfile(stage / filename, src / (tag + "-" + label + ".glb"))
            items.append(dict(id=tag + "-" + label, unlit=True))
    (OUT / "plans.json").write_text(json.dumps(notes))
    (OUT / "sources.json").write_text(json.dumps(items))
    godot(OUT, "render_beta.gd", [], False)


def audit():
    records = json.loads((OUT / "plans.json").read_text())
    panels = []
    for tag, row in records.items():
        if not row:
            continue
        ref = [input_brightness(v) for v in views(read(HOME, tag[:-2]))]
        images = [
            views(read(folder(tag) if mode in MODES[:2] else OUT, tag + "-" + mode))
            for mode in MODES
        ]
        for mode, other in zip(MODES, images, strict=True):
            row[mode + "_scores"] = [
                measure(*r)["anchored"][:2]
                for r in zip(ref, images[0], other, strict=True)
            ]
        row["regional"] = [
            regional_error(r, group) for r, *group in zip(ref, *images, strict=True)
        ]
        if tag.endswith("-0"):
            panels.append([ref, *images])
        print(tag, flush=True)
    (ROOT / "docs/experimentos/eye-band.json").write_text(
        json.dumps(records, indent=2) + "\n"
    )
    return panels


if __name__ == "__main__":
    if "--audit" not in sys.argv:
        prepare()
    audit()
