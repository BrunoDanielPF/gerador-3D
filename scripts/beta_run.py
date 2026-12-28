"""Run exactly one production attempt per reference, with an independent Godot check."""

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import traceback
from filelock import FileLock

if __package__:
    from . import beta_manifest as m
else:
    import beta_manifest as m
from app.model_job_state import read_verified_export


def ordered(rows):
    groups = [[r for r in rows if r["category"] == group] for group in m.GROUPS]
    return [r for batch in zip(*groups, strict=True) for r in batch]


def sheet(row):
    path = m.HOME / "sheets" / (row["id"] + ".png")
    if m.sha(path) != row["sheet_sha256"]:
        raise ValueError(row["id"])
    return path


def attempt(row, folder, engine, project):
    source = sheet(row)
    folder.mkdir()
    shutil.copyfile(source, folder / "source.png")
    (folder / "request.json").write_text(json.dumps(row["request"]), encoding="utf8")
    start = time.monotonic()
    result = {"id": row["id"], "stage": "generation", "technical": False}
    with (folder / "run.log").open("w", encoding="utf8") as log:

        def run(cmd):
            subprocess.run(
                cmd,
                cwd=m.ROOT,
                env=dict(os.environ, PYTHONIOENCODING="utf8"),
                stdout=log,
                stderr=subprocess.STDOUT,
                check=True,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )

        try:
            run([sys.executable, m.WORKER, "--job", folder])
            result["stage"] = "package"
            meta = read_verified_export(folder)
            result.update(
                seconds=meta["generation_seconds"],
                vram_mb=meta["peak_vram_mb"],
                gpu=meta["gpu"],
                model_sha256=m.sha(folder / "model.glb"),
            )
            result["stage"] = "godot"
            motion = bool(meta.get("motion", {}).get("accepted"))
            run(
                [
                    engine,
                    "--headless",
                    "--path",
                    project,
                    "--script",
                    m.ROOT / "scripts/check_beta.gd",
                    "--",
                    folder,
                    "motion" if motion else "static",
                ]
            )
            if not (folder / "godot.ok").is_file():
                raise ValueError("Missing Godot receipt")
            result.update(godot=True, motion=motion)
            if row["request"]["animated_parts"] and not motion:
                result.update(stage="missing-motion")
            else:
                result.update(technical=True, stage="review")
        except Exception:
            traceback.print_exc(file=log)
    result["elapsed"] = round(time.monotonic() - start, 1)
    (folder / "result.json").write_text(json.dumps(result, indent=2), encoding="utf8")
    return result


def batch(limit):
    data = json.loads(m.MANIFEST.read_text())
    rows = data["cases"]
    m.validate(rows)
    if data["generator"] != m.version():
        raise ValueError("Generator changed")
    for row in rows:
        sheet(row)
    engine = shutil.which("godot_console")
    if not engine:
        raise FileNotFoundError("godot_console")
    project = m.HOME / "godot"
    project.mkdir(exist_ok=True)
    (project / "project.godot").write_text("config_version=5\n")
    jobs = m.HOME / "jobs"
    jobs.mkdir(exist_ok=True)
    pending = [r for r in ordered(rows) if not (jobs / r["id"]).exists()]
    for row in pending[:limit]:
        if (m.HOME / "PAUSE").exists():
            print("Paused between cases", flush=True)
            break
        if (
            m.version() != data["generator"]
            or shutil.disk_usage(jobs).free < 5 * 1024**3
        ):
            raise RuntimeError("Check version or disk")
        print(row["id"], flush=True)
        result = attempt(row, jobs / row["id"], engine, project)
        print(result, flush=True)
        if result["stage"] not in ("review", "missing-motion"):
            break


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, choices=range(1, 101), default=5)
    with FileLock(m.HOME / "batch.lock", timeout=0):
        batch(parser.parse_args().limit)
