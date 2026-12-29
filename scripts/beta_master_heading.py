"""Replay a flagged master before regional edits, segmentation, painting and rigging."""

import json
from pathlib import Path
import shutil
import sys
import time
import tempfile
import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_manifest import HOME, sha
from app.generation_lock import run_exclusive
from app.model_job_state import read_verified_export
from app.process_preview import ProcessJournal, reference_analysis
from scripts.reconstruct_multiview import finish
from private_studio.heading import inspect

OUT = HOME.parent / "master-heading-replay"


def replay(src, *, paired=False):
    if (
        sha(src / "model.glb")
        != json.loads((src / "result.json").read_text())["model_sha256"]
    ):
        raise ValueError("Changed input")
    target = OUT / src.name
    if target.exists():
        return read_verified_export(target)
    settings = json.loads((src / "request.json").read_text())
    mesh = trimesh.load(src / "model-high.glb", force="mesh", process=False)
    proxy = (
        mesh.simplify_quadric_decimation(face_count=16000)
        if len(mesh.faces) > 16000
        else mesh
    )
    if paired:
        from private_studio.orientation import inspect as paired_check

        check = paired_check(proxy, src)
        check["suspect"] = check["suggested_degrees"] == 180
    else:
        check = inspect(proxy, src)
    print(src.name, check, flush=True)
    if not check["suspect"]:
        return None
    obs = json.loads((src / "observations.json").read_text())
    if len(obs["sha256"]) != 8 or not all(
        sha(src / "references" / (r + ".png")) == h for r, h in obs["sha256"].items()
    ):
        raise ValueError("Mismatched evidence")
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=OUT) as temp:
        stage = Path(temp) / src.name
        stage.mkdir()
        export(src, stage, mesh, settings, check)
        read_verified_export(stage)
        stage.rename(target)
    return read_verified_export(target)


def export(src, target, mesh, settings, check):
    for name in ["request.json", "source.png", "observations.json"]:
        shutil.copyfile(src / name, target / name)
    shutil.copytree(src / "references", target / "references")
    started = time.monotonic()
    journal = ProcessJournal(target)
    reference_analysis(target / "references", target / "process")
    journal.publish(
        35, "Teste de orientação do mestre antes da segmentação.", "geometry"
    )
    mesh.apply_transform(
        trimesh.transformations.rotation_matrix(np.pi, [0, 1, 0], mesh.bounds.mean(0))
    )
    finish(
        target,
        settings,
        journal,
        mesh,
        dict(engine="Teste de orientação", source=src.name, heading=check),
        None,
        started,
        replay=True,
    )


def main():
    flagged = json.loads(
        (
            Path(__file__).resolve().parents[1] / "docs/experimentos/heading.json"
        ).read_text()
    )
    for key, record in flagged.items():
        if record["suspect"]:
            meta = replay(HOME / "jobs" / key)
            if meta:
                print(
                    key,
                    meta["motion"]["accepted"],
                    meta["motion"].get("reason"),
                    flush=True,
                )


if __name__ == "__main__":
    run_exclusive(main)
