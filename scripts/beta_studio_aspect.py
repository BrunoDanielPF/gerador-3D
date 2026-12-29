"""Build the private packages from verified originals, compare GLBs and replay accepted clips."""

import sys
import json
import shutil
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_aspect_levels import (
    HOME,
    ROOT,
    OUT,
    STEMS,
    godot,
    read_verified_export,
)
from private_studio.aspect_package import build
from app.rigid_parts import digest
from app.asset_attributes import load_paint_mesh
from scripts.beta_aspect_motion import check

BASE = OUT.parent / "studio-aspect-v2"
KEYS = [
    "cars__SUV",
    "animatedfish__Whale",
    "rpg__Book",
    "cars__Taxi",
    "publictransport__Ambulance",
    "kaykit__Barbarian",
    "animatedmech__Mike",
    "cars__Cop",
]


def measurements(meta):
    levels = meta["paint_variant"]["levels"]
    if len(levels) != 3 or any(
        len(level[side]) != 8 for level in levels for side in ("original", "adjusted")
    ):
        raise ValueError("Incomplete comparison")
    result = {}
    for side in ("original", "adjusted"):
        scores = np.mean(
            [row[:3] for level in levels for row in level[side].values()], axis=0
        )
        result[side] = dict(zip(["iou", "rgb", "gradient"], scores.round(5).tolist()))
    result["review"] = sorted(
        {
            role
            for level in levels
            for role, row in level["adjusted"].items()
            if any(score is not None and score < 0.65 for score in row[3])
        }
    )
    return result


def run(key):
    job = HOME / "jobs" / key
    folder = BASE / key / "studio"
    if not folder.exists():
        shutil.copytree(job, folder)
    package = folder / "aspect"
    result = (
        dict(available=True)
        if package.exists()
        else build(folder, lambda i: print(key, i, flush=True))
    )
    if not result.get("available"):
        return result
    meta = read_verified_export(package)
    if len(meta["reference_cameras"]) != 8 or any(
        not (package / f).is_file() for f in meta["reference_images"].values()
    ):
        raise ValueError("Missing previews")
    for stem in STEMS:
        name = stem + ".glb"
        if digest(job / name) != digest(folder / name) or digest(
            OUT / key / "paint" / name
        ) != digest(package / name):
            raise ValueError("Unexpected model " + name)
    mesh = load_paint_mesh(package / "model.glb")
    if not np.allclose(meta["bounds"], mesh.bounds):
        raise ValueError("Invalid bounds")
    result["matched"] = 3
    result.update(measurements(meta))
    if meta.get("motion", {}).get("accepted"):
        pack = BASE / key / "car"
        pack.mkdir(exist_ok=True)
        shutil.copyfile(package / "godot-asset.zip", pack / "godot-asset.zip")
        godot(pack.parent, "check_package_motion.gd", ["car"])
        for i in range(3):
            f = f"poses-{i}.json"
            check(
                json.loads((OUT / key / "animation/before/car" / f).read_text()),
                json.loads((pack / f).read_text()),
                meta["paint_variant"]["transform"],
            )
        result["poses"] = 99
    return result


if __name__ == "__main__":
    records = {}
    for key in KEYS:
        records[key] = run(key)
        print(key, records[key], flush=True)
        (BASE / "results.json").write_text(json.dumps(records))
    (ROOT / "docs/experimentos/studio-aspect.json").write_text(
        json.dumps(records, indent=2) + "\n"
    )
