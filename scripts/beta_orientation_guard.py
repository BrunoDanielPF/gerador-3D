"""Replay the prepaint orientation decision on archived gray volumes."""

import json
import sys
from pathlib import Path
import trimesh
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_manifest import HOME, ROOT
from private_studio.orientation import inspect
from scripts.beta_heading import trial, load_paint_mesh


def run():
    out = {}
    for batch in sorted((ROOT / "docs/experimentos").glob("beta-*.json")):
        if batch.stem != "beta-piloto" and int(batch.stem.split("-")[-1]) > 83:
            continue
        for key, entry in json.loads(batch.read_text(encoding="utf8")).items():
            job = HOME / "jobs" / key
            mesh = trimesh.load(job / "process/volume.glb", force="mesh")
            result = inspect(mesh, job)
            result["orientation_scale_failed"] = not all(
                v["orientation_scale"] for v in entry["review"]["views"].values()
            )
            if result["suggested_degrees"]:
                result["godot"] = trial(job, load_paint_mesh(job / "model.glb"))
            out[key] = result
            gain = np.subtract(result["opposite"], result["original"])
            if (
                result["orientation_scale_failed"]
                or result["suggested_degrees"]
                or gain.mean() > 0.01
            ):
                print(key, result["suggested_degrees"], gain.round(3), flush=True)
    if len(out) != 83:
        raise ValueError(len(out))
    (ROOT / "docs/experimentos/orientation-guard.json").write_text(
        json.dumps(out, indent=2) + "\n"
    )


if __name__ == "__main__":
    run()
