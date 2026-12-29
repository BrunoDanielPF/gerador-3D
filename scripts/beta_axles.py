"""Replay wheel partition with cross sections, retaining original geometry and paint."""

import sys
import json
import shutil
import tempfile
from pathlib import Path
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_master_heading import OUT
from scripts.beta_manifest import HOME, ROOT
from scripts.beta_wheel_review import stage, frames, report, read_verified_export
from private_studio.axles import candidate
from app.semantic_generation import deliver
from app.mesh import package_asset
from app.rigid_parts import digest


def test(folder):
    meta = read_verified_export(folder)
    plan = meta["motion"]["levels"][0]["proposal"]
    meshes = [
        trimesh.load(folder / item["file"], force="mesh", process=False)
        for item in meta["lods"]
    ]
    choice = candidate(meshes, plan)
    if choice is None:
        return dict(selected=False)
    cost, proposal, old, new = choice
    base = HOME.parent / "axles" / folder.name
    base.mkdir(exist_ok=True, parents=True)
    dest = base / "trial"
    if not dest.exists():
        with tempfile.TemporaryDirectory(dir=base) as tmp:
            work = Path(tmp) / "build"
            shutil.copytree(
                folder,
                work,
                ignore=shutil.ignore_patterns(
                    "*.npz",
                    "*.log",
                    "result.json",
                    "review.json",
                    "comparison.png",
                    "godot-asset.zip",
                    "motion-*",
                ),
            )
            motion = deliver(work, meta, proposal)
            if not motion["accepted"]:
                return dict(selected=False, reason=motion.get("reason"))
            meta["motion"] = motion
            (work / "metadata.json").write_text(json.dumps(meta), encoding="utf8")
            package_asset(work)
            read_verified_export(work)
            work.rename(dest)
    test_meta = read_verified_export(dest)
    if (
        test_meta["motion"]["levels"][0]["proposal"]["fit"]["parameters"]
        != proposal["fit"]["parameters"]
    ):
        raise ValueError("Stale proposal")
    for item in meta["lods"]:
        if digest(folder / item["file"]) != digest(dest / item["file"]):
            raise ValueError("Static mesh changed")
    folders = {"original": folder, "new": dest}
    stage(base, folders)
    for name in folders:
        for i in range(3):
            if (
                len(json.loads((base / name / "car" / f"poses-{i}.json").read_text()))
                != 33
            ):
                raise ValueError("Playback failed")
    report(base, frames(base, folders))
    return dict(
        selected=True,
        parameters=proposal["fit"]["parameters"],
        previous=plan["fit"]["parameters"],
        max_runout=cost,
        baseline=old,
        adjusted=new,
    )


if __name__ == "__main__":
    results = {}
    for folder in [
        OUT / "publictransport__Ambulance",
        *[HOME / "jobs" / key for key in ["cars__Taxi", "cars__Cop", "cars__SUV"]],
    ]:
        row = test(folder)
        results[folder.name] = row
        print(folder.name, row["selected"], row.get("reason"), flush=True)
    (ROOT / "docs/experimentos/axles.json").write_text(
        json.dumps(results, indent=2) + "\n"
    )
