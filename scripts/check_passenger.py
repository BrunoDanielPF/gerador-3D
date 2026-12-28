"""Rebuild only the animated delivery from frozen game exports."""

from audit_package_quality import models, run
from app.semantic_generation import deliver
from app.mesh import package_asset
from app.model_job_state import read_verified_export
import shutil
import json

out = run.parent / "passenger-v1"


def check(key):
    current = models / (run / (key + ".txt")).read_text().strip()
    meta = read_verified_export(current)
    plan = meta["motion"]["levels"][0]["proposal"]
    folder = out / key
    folder.mkdir(parents=True, exist_ok=True)
    for file in current.iterdir():
        if file.is_file() and (
            file.name.startswith("model")
            or file.name
            in (
                "observations.json",
                "GODOT.md",
                "godot_vertex_colors.gd",
                "collision.glb",
            )
        ):
            shutil.copyfile(file, folder / file.name)
    shutil.copytree(current / "references", folder / "references", dirs_exist_ok=True)
    meta["settings"]["passenger_motion"] = True
    motion = deliver(folder, meta, plan)
    print(
        key,
        motion.get("accepted"),
        motion.get("passenger"),
        motion.get("reason"),
        flush=True,
    )
    assert motion["accepted"]
    meta["motion"] = motion
    (folder / "metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf8")
    package_asset(folder)
    read_verified_export(folder)
    for lod in meta["lods"]:
        assert (folder / lod["file"]).read_bytes() == (
            current / lod["file"]
        ).read_bytes()


if __name__ == "__main__":
    for key in ("cat", "capy", "chest", "fisher"):
        check(key)
