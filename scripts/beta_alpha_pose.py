"""Evaluate alpha-only camera registration, independently of eye coordinates."""

import sys
import json
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.experiment_facial_tracks import CASES, ROOT
from app.asset_attributes import load_paint_mesh
from private_studio.silhouette import align
from private_studio.alpha_pose import calibrate
from private_studio.eye_rays import depths_for, measure, tracks
from private_studio.drawn_eyes import detect, references

HOME = ROOT / "data/experiments/beta-v1/jobs"
OUT = ROOT / "data/experiments/alpha-pose"
REPORT = ROOT / "docs/experimentos"


def audit(folder):
    mesh = load_paint_mesh(folder / "model.glb")
    transforms = {}
    base = align(mesh, folder, 512, transforms=transforms)
    fit, stats = calibrate(mesh, base)
    result = dict(views=stats)
    group = detect(references(folder))
    if group:
        for key, cameras in [("base", base), ("fit", fit)]:
            matrices = {r: cameras[r][0] for r in group}
            depths = depths_for(mesh, matrices)
            result[key] = [
                measure(t, matrices, depths) for t in tracks(group, transforms)
            ]
    return result


def run():
    jobs = sorted(HOME.iterdir())
    assert len(jobs) == 100
    results = {}
    for folder in jobs:
        results[folder.name] = audit(folder)
        if len(results) % 10 == 0:
            print(len(results), flush=True)
    user = {k: audit(ROOT / "data/models" / name) for k, name in CASES.items()}
    rows = [v for case in results.values() for v in case["views"].values()]
    print(
        len(rows),
        sum(v["after"] > v["before"] for v in rows),
        np.mean([v["after"] - v["before"] for v in rows]),
    )
    (REPORT / "alpha-pose.json").write_text(
        json.dumps(dict(controls=results, illustrations=user), indent=2) + "\n"
    )


if __name__ == "__main__":
    run()
