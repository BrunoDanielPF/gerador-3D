"""Verify private delivery on disposable copies of previously evaluated jobs."""

import json
from pathlib import Path
import tempfile
import shutil
import zipfile
from beta_paint_veto import HOME, OUT, ROOT
from private_studio.paint_package import build_variant, read_verified_export
from app.rigid_parts import digest


def run():
    report = {}
    for key in json.loads((OUT / "plan.json").read_text()):
        with tempfile.TemporaryDirectory(dir=OUT) as tmp:
            path = Path(tmp) / key
            shutil.copytree(
                HOME.parent / "paint-packs" / key,
                path,
                ignore=shutil.ignore_patterns("*.npz", "*.log"),
            )
            original = [digest(path / p / "godot-asset.zip") for p in ["", "paint"]]
            entry = report[key] = dict(available=build_variant(path, selective=True))
            assert original == [
                digest(path / p / "godot-asset.zip") for p in ["", "paint"]
            ]
            if entry["available"]:
                base = path / "selective"
                meta = read_verified_export(base)
                assert (
                    meta["paint_variant"]["method"] == "selective"
                    and not meta["paint_variant"]["approved"]
                )
                entry["protected"] = [
                    level.get("withheld_views", [])
                    for level in meta["paint_variant"]["levels"]
                ]
                with zipfile.ZipFile(base / "godot-asset.zip") as z:
                    for lod in meta["lods"]:
                        name = lod["file"]
                        assert (
                            z.read(name)
                            == (base / name).read_bytes()
                            == (OUT / key / name).read_bytes()
                        )
            else:
                assert not (path / "selective").exists()
            print(key, entry, flush=True)
    (ROOT / "docs/experimentos/veto-packages.json").write_text(
        json.dumps(report, indent=2) + "\n"
    )


if __name__ == "__main__":
    run()
