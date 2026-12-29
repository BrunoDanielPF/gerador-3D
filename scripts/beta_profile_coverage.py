"""Measure abstention on the full development cohort without regenerating assets."""

import sys
import json
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_eye_band import HOME, ROOT, load_paint_mesh, parallel_cameras
from private_studio.head_envelope import shoulders
from private_studio.eye_band import pairs, detect
from private_studio.eye_depth import fit


def scan():
    result = {}
    for job in sorted((HOME / "jobs").iterdir()):
        if not (job / "model.glb").exists():
            continue
        mesh = load_paint_mesh(job / "model.glb")
        cameras = parallel_cameras(mesh, job)
        frame = np.asarray(cameras["front"][0])
        region = shoulders(frame)
        state = "no_region"
        if region:
            state = "no_pair"
            if pairs(frame, region):
                state = "oblique"
                if detect(mesh, cameras, region):
                    state = "profile"
                    if fit(mesh, cameras, region):
                        state = "candidate"
        result[job.name] = state
        print(job.name, state, flush=True)
    (ROOT / "docs/experimentos/profile-coverage.json").write_text(
        json.dumps(result, indent=2) + "\n"
    )


if __name__ == "__main__":
    scan()
