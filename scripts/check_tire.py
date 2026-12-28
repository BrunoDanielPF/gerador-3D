"""Replay the private post-process on verified copies. No benchmark writes."""

import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.model_job_state import read_verified_export
from private_studio.multiview import recover
from app.rigid_parts import digest

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/experiments"
OUT = DATA / "tire-packages"
CASES = {
    "cat": DATA / "passenger-v1/cat",
    "capy": DATA / "passenger-v1/capy",
    "car": DATA / "beta-v1/jobs/cars__Cop",
}


def main():
    stats = {}
    for name, source in CASES.items():
        dest = OUT / name
        if not dest.exists():
            shutil.copytree(source, dest)
        if not read_verified_export(dest)["motion"].get("tires"):
            assert recover(dest)
        meta = read_verified_export(dest)
        assert not recover(dest)
        stats[name] = []
        for index, (row, report) in enumerate(
            zip(meta["motion"]["levels"], meta["motion"]["tires"], strict=True)
        ):
            static = meta["lods"][index]["file"]
            assert digest(source / static) == digest(dest / static)
            assert digest(dest / row["file"]) == row["motion_sha256"]
            stats[name].append(
                dict(
                    wheels=report,
                    relative_volume_error=row["relative_volume_error"],
                    min_iou=min(v["iou"] for v in row["views"].values()),
                    max_mae=max(v["mae"] for v in row["views"].values()),
                    max_overlap=max(max(v["overlap"]) for v in row["parts"].values()),
                    sha256=row["motion_sha256"],
                )
            )
        print(name, "verified", flush=True)
    (ROOT / "docs/experimentos/tire-v1.json").write_text(
        json.dumps(stats, indent=2) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    main()
