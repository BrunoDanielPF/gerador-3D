"""Exercise private studio delivery on copies of verified controls."""

import sys
import json
import tempfile
import shutil
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_manifest import HOME
from private_studio.paint_package import build_variant
from app.model_job_state import read_verified_export
from scripts.beta_manifest import ROOT


def main():
    out = {}
    for key in [
        "survival__Radio",
        "animatedfish__Shark",
        "easyenemy__Frog",
        "kaykit__Mage",
    ]:
        with tempfile.TemporaryDirectory(dir=HOME.parent) as d:
            folder = Path(d) / key
            shutil.copytree(HOME / "jobs" / key, folder)
            tested = []
            ok = build_variant(folder, tested.append, parallel=True)
            out[key] = dict(available=ok, checked=tested)
            if ok:
                m = read_verified_export(folder / "parallel")
                out[key]["marks"] = [
                    len(lod["mark_deltas"]) for lod in m["paint_variant"]["levels"]
                ]
                out[key]["same_as_godot"] = [
                    (folder / "parallel" / lod["file"]).read_bytes()
                    == (
                        HOME.parent / "parallel-levels" / key / lod["file"]
                    ).read_bytes()
                    for lod in m["lods"]
                ]
            print(key, out[key], flush=True)
    (ROOT / "docs/experimentos/parallel-package.json").write_text(
        json.dumps(out, indent=2) + "\n"
    )


if __name__ == "__main__":
    main()
