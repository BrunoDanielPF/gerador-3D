"""Verify actual private exports in copied projects, including animation tracks."""

import sys
import json
import shutil
from pathlib import Path
from zipfile import ZipFile
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_detail_guard import (
    HOME,
    ROOT,
    OUT,
    KEYS,
    MOTION,
    sha,
    godot,
    image_and_buffer,
)
from private_studio.paint_package import build_variant, read_verified_export


def run():
    report = {}
    for k in KEYS:
        job = HOME / "jobs" / k
        path = OUT / "packages" / k
        if not path.exists():
            shutil.copytree(
                job,
                path,
                ignore=shutil.ignore_patterns(
                    "*.npz", "*.log", "detail", "paint", "openings"
                ),
            )
        if not (path / "detail").exists() and not build_variant(path, detail=True):
            report[k] = False
            print(k, "abstained", flush=True)
            continue
        test = path / "detail"
        data = read_verified_export(test)["paint_variant"]
        assert data["method"] == "detail" and not data["approved"]
        car = path / "checks/car"
        car.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(test / "godot-asset.zip", car / "godot-asset.zip")
        godot(car.parent, "check_package_motion.gd", ["car"])
        with ZipFile(car / "godot-asset.zip") as package:
            for i, stem in enumerate(["model", "model-lod1", "model-lod2"]):
                pose = f"poses-{i}.json"
                assert sha(car / pose) == sha(MOTION / k / "before/car" / pose)
                for name in [stem + ".glb", f"motion-{i}.glb"]:
                    assert sha(path / name) == sha(job / name)
                    assert package.read(name) == (test / name).read_bytes()
                    assert np.array_equal(
                        image_and_buffer(test / name)[0],
                        image_and_buffer(OUT / k / "detail" / name)[0],
                    )
        report[k] = data
        print(k, "verified", flush=True)
    (ROOT / "docs/experimentos/detail-packages.json").write_text(
        json.dumps(report, indent=2) + "\n"
    )


if __name__ == "__main__":
    run()
