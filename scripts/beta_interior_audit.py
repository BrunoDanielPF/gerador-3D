"""Rebuild private comparison and verify published diagnostics in both reports."""

import sys
import json
import tempfile
import shutil
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_aspect_levels import (
    ROOT,
    HOME,
    STEMS,
    read_verified_export,
    image_and_buffer,
)
from private_studio.paint_package import build_variant
from private_studio.wheel_caps import inspect_paint


def audit(key):
    with tempfile.TemporaryDirectory(dir=HOME.parent) as tmp:
        folder = Path(tmp) / "model"
        shutil.copytree(HOME / "jobs" / key, folder)
        if not build_variant(folder, parallel=True):
            raise ValueError("No comparison")
        stage = folder / "parallel"
        meta = read_verified_export(stage)["paint_variant"]
        report = json.loads((stage / "quality-report.json").read_text(encoding="utf8"))[
            "paint_variant"
        ]
        if report != meta:
            raise ValueError("Inconsistent review")
        result = []
        for i, stem in enumerate(STEMS):
            clip = f"motion-{i}.glb"
            colors = [image_and_buffer(p / clip)[0] for p in (folder, stage)]
            measured = inspect_paint(folder / clip, *colors)
            if measured != meta["levels"][i]["wheel_interior"]:
                raise ValueError("Diagnostic mismatch")
            result.append(measured)
        return result


if __name__ == "__main__":
    records = {}
    for k in ["publictransport__Ambulance", "cars__Cop"]:
        records[k] = audit(k)
        print(k, [row["status"] for row in records[k]], flush=True)
    (ROOT / "docs/experimentos/interior-audit.json").write_text(
        json.dumps(records, indent=2) + "\n"
    )
