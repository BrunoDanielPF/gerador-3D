"""Validate motion refinements in a staged copy, inside the same GPU lock."""

import sys
import json
import shutil
import tempfile
from pathlib import Path
from app.generation_lock import run_exclusive
from app.model_job_state import read_verified_export


def recover(folder):
    meta = read_verified_export(folder)
    if not meta.get("settings", {}).get("animated_parts"):
        return False
    if meta.get("motion", {}).get("accepted"):
        return refine_tires(folder, meta)
    from .neck import detect
    from app.semantic_generation import deliver

    plan = detect(folder)
    if plan is None:
        return False
    with tempfile.TemporaryDirectory(dir=folder.parent) as temporary:
        stage = Path(temporary) / "stage"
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
        with (stage / "GODOT.md").open("a", encoding="utf8") as doc:
            doc.write(
                "\nAbra motion-0.tscn para o movimento de cabeça. Mantenha motion_body.gd junto das cenas.\n"
            )
        return publish(folder, stage, meta)


def publish(folder, stage, meta):
    from app.mesh import package_asset

    backup = stage.parent / "backup"
    backup.mkdir()
    (stage / "metadata.json").write_text(
        json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf8"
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


def refine_tires(folder, meta):
    motion = meta["motion"]
    levels = motion.get("levels", [])
    if (
        motion.get("tires")
        or len(levels) != 3
        or any(row.get("proposal", {}).get("kind") != "wheels" for row in levels)
    ):
        return False
    from .tire import repair, audit
    from app.rigid_parts import digest

    reports = []
    with tempfile.TemporaryDirectory(dir=folder.parent) as temporary:
        stage = Path(temporary) / "stage"
        shutil.copytree(folder, stage)
        for index, row in enumerate(levels):
            name = f"motion-{index}.glb"
            report = repair(folder / name, stage / name)
            checks = audit(
                folder / name,
                stage / name,
                folder / meta["lods"][index]["file"],
                report,
            )
            if not checks["accepted"]:
                return False
            reports.append(report)
            row["views"] = checks["views"]
            row["relative_volume_error"] = checks["relative_volume_error"]
            row["motion_sha256"] = digest(stage / name)
            for key, part in row["parts"].items():
                part.update(
                    overlap=checks["overlap"][key],
                    sampled_degrees=list(range(0, 360, 15)),
                )
        if not any(wheel["amount"] for rep in reports for wheel in rep.values()):
            return False
        motion["tires"] = reports
        return publish(folder, stage, meta)


def heading_check(folder):
    from app.asset_attributes import load_paint_mesh
    from .heading import inspect

    if not (folder / "references").is_dir():
        return {"state": "unavailable"}
    report = inspect(load_paint_mesh(folder / "model.glb"), folder)
    suspect = report["suspect"]
    volume = folder / "process" / "volume.glb"
    if not suspect and volume.is_file():
        import trimesh
        from .orientation import inspect as inspect_volume

        try:
            check = inspect_volume(trimesh.load(volume, force="mesh"), folder)
            report["volume"] = check
            suspect = check["suggested_degrees"] == 180
        except (ValueError, OSError, RuntimeError):
            report["volume"] = {"state": "unavailable"}
    return {"state": "review" if suspect else "clear", "diagnostic": report}


def generate():
    from scripts.reconstruct_multiview import main

    main()
    folder = Path(sys.argv[sys.argv.index("--job") + 1])
    try:
        recover(folder)
    except (ValueError, RuntimeError, OSError, ImportError, KeyError):
        read_verified_export(folder)
    from app.model_job_state import atomic_job_json

    marker = folder / "paint-progress.json"

    def notify(level):
        atomic_job_json(marker, dict(level=level))

    try:
        from .paint_package import build_variant

        if build_variant(folder, notify):
            try:
                build_variant(
                    folder,
                    lambda level: atomic_job_json(
                        marker, dict(state="selective", level=level)
                    ),
                    selective=True,
                )
            except Exception:
                read_verified_export(folder / "paint")
            atomic_job_json(marker, dict(state="ready"))
            try:
                build_variant(folder, notify, openings=True)
            except Exception:
                read_verified_export(folder / "paint")
        else:
            atomic_job_json(marker, dict(state="unchanged"))
    except Exception:
        # Optional variant failures must not hide a verified original.
        read_verified_export(folder)
        atomic_job_json(marker, dict(state="unavailable"))

    if (folder / "parallel-request.json").is_file():
        try:

            def parallel_progress(level):
                atomic_job_json(marker, dict(state="parallel", level=level))

            rejection = {}
            available = build_variant(
                folder, parallel_progress, parallel=True, rejection=rejection
            )
            if not available and rejection:
                atomic_job_json(folder / "parallel-review.json", rejection)
            atomic_job_json(
                marker,
                dict(state="parallel_ready" if available else "parallel_skipped"),
            )
        except Exception:
            read_verified_export(folder)
            atomic_job_json(marker, dict(state="parallel_unavailable"))

    if (folder / "detail-request.json").is_file():
        try:

            def detail_progress(level):
                atomic_job_json(marker, dict(state="detail", level=level))

            available = build_variant(folder, detail_progress, detail=True)
            atomic_job_json(
                marker, dict(state="detail_ready" if available else "detail_skipped")
            )
        except Exception:
            read_verified_export(folder)
            atomic_job_json(marker, dict(state="detail_unavailable"))

    if (folder / "aspect-request.json").is_file():
        try:
            from .aspect_package import build

            review = build(
                folder,
                lambda level: atomic_job_json(
                    marker, dict(state="aspect", level=level)
                ),
            )
            atomic_job_json(folder / "aspect-review.json", review)
            atomic_job_json(
                marker,
                dict(
                    state="aspect_ready"
                    if review.get("available")
                    else "aspect_skipped"
                ),
            )
        except Exception:
            read_verified_export(folder)
            atomic_job_json(marker, dict(state="aspect_unavailable"))
    try:
        from .alpha_pose import review as pose_review

        poses = pose_review(folder, folder / "pose-review.png")
        atomic_job_json(folder / "pose-review.json", poses)
    except Exception:
        read_verified_export(folder)
    try:
        from .drawn_eyes import review

        evidence = review(folder, folder / "eye-review.png")
        if evidence:
            atomic_job_json(folder / "eye-review.json", evidence)
            from .arc_cleanup import review as arc_review

            arcs = arc_review(
                folder, evidence.get("features"), folder / "arc-review.png"
            )
            if arcs:
                atomic_job_json(folder / "arc-review.json", arcs)
    except Exception:
        # A failed optional crop must never invalidate the verified asset.
        read_verified_export(folder)
    try:
        heading = heading_check(folder)
    except Exception:
        # An advisory cannot invalidate a verified export.
        heading = {"state": "unavailable"}
    try:
        atomic_job_json(folder / "heading-check.json", heading)
    except OSError:
        read_verified_export(folder)


if __name__ == "__main__":
    run_exclusive(generate)
