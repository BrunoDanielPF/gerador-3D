"""Retry missing articulation after production export, inside the same GPU lock."""

import sys
import json
import shutil
import tempfile
from pathlib import Path
from app.generation_lock import run_exclusive
from app.model_job_state import read_verified_export


def recover(folder):
    meta = read_verified_export(folder)
    if meta.get("motion", {}).get("accepted") or not meta.get("settings", {}).get(
        "animated_parts"
    ):
        return False
    from .neck import detect
    from app.semantic_generation import deliver
    from app.mesh import package_asset

    plan = detect(folder)
    if plan is None:
        return False
    with tempfile.TemporaryDirectory(dir=folder.parent) as temporary:
        stage = Path(temporary) / "stage"
        backup = Path(temporary) / "backup"
        backup.mkdir()
        shutil.copytree(folder, stage)
        motion = deliver(stage, meta, plan)
        if not motion.get("accepted"):
            return False
        motion["mode"] = "t_pose_head"
        motion["previous_reason"] = meta.get("motion", {}).get("reason")
        meta["motion"] = motion
        meta["limitations"] = [
            v for v in meta.get("limitations", []) if v != "No rig or animation"
        ]
        (stage / "metadata.json").write_text(
            json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf8"
        )
        with (stage / "GODOT.md").open("a", encoding="utf8") as doc:
            doc.write(
                "\nAbra motion-0.tscn para o movimento de cabeça. Mantenha motion_body.gd junto das cenas.\n"
            )
        package_asset(stage)
        read_verified_export(stage)
        files = [
            "motion_body.gd",
            *[
                f"motion-{i}.{ext}"
                for i in range(len(meta["lods"]))
                for ext in ("glb", "tscn")
            ],
            "GODOT.md",
            "metadata.json",
            "godot-asset.zip",
        ]
        replaced = []
        try:
            for name in files:
                if (folder / name).exists():
                    shutil.copyfile(folder / name, backup / name)
                (stage / name).replace(folder / name)
                replaced.append(name)
            read_verified_export(folder)
        except Exception:
            for name in reversed(replaced):
                if (backup / name).exists():
                    (backup / name).replace(folder / name)
                else:
                    (folder / name).unlink(missing_ok=True)
            raise
    return True


def generate():
    from scripts.reconstruct_multiview import main

    main()
    folder = Path(sys.argv[sys.argv.index("--job") + 1])
    try:
        recover(folder)
    except (ValueError, RuntimeError, OSError, ImportError, KeyError):
        read_verified_export(folder)


if __name__ == "__main__":
    run_exclusive(generate)
