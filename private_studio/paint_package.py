"""Secondary paint export. Never overwrite an original or a previously reviewed variant."""

from pathlib import Path
import tempfile
import shutil
import json
import io
import struct
import numpy as np
from PIL import Image
from app.model_job_state import read_verified_export
from app.asset_attributes import replace_base_color_texture
from app.mesh import package_asset
from app.rigid_parts import digest
from .paint import proposals


def image_and_buffer(path):
    data = path.read_bytes()
    size = struct.unpack_from("<I", data, 12)[0]
    tree = json.loads(data[20 : 20 + size])
    binary = data[28 + size :]
    if len(tree["materials"]) != 1:
        raise ValueError("Multiple materials")
    texture = tree["materials"][0]["pbrMetallicRoughness"]["baseColorTexture"]["index"]
    source = tree["textures"][texture]["source"]
    view = tree["bufferViews"][tree["images"][source]["bufferView"]]
    offset = view.get("byteOffset", 0)
    with Image.open(io.BytesIO(binary[offset : offset + view["byteLength"]])) as image:
        return np.array(image.convert("RGB")), binary, tree.get("accessors", [])


def update(source, stage, name, old, new):
    pixels, binary, accessors = image_and_buffer(source / name)
    if not np.array_equal(pixels, old):
        raise ValueError("Unexpected source texture")
    replace_base_color_texture(source / name, stage / name, new)
    revised, blob, layout = image_and_buffer(stage / name)
    if (
        not np.array_equal(revised, np.asarray(new))
        or not blob.startswith(binary)
        or accessors != layout
    ):
        raise ValueError("Invalid variant")


def opening_trial(stats, baseline):
    if stats["extra_filled"] < max(1000, stats["gaps"] * 0.01):
        return False
    if sum(v > 0 for v in stats["openings"].values()) < 2:
        return False
    scores = stats["scores"]
    check = np.asarray(scores["openings"])
    control = np.asarray(scores[baseline])
    if (
        check.shape != (8, 3)
        or control.shape != check.shape
        or not np.isfinite([check, control]).all()
    ):
        return False
    return bool(
        check[:, 0].mean() + 1 < control[:, 0].mean()
        and check[:, 0].mean() < np.mean(scores["original"], axis=0)[0]
    )


def build_variant(
    folder,
    notify=None,
    *,
    openings=False,
    detail=False,
    selective=False,
    parallel=False,
    rejection=None,
):
    folder = Path(folder)
    if sum([openings, detail, selective, parallel]) > 1:
        raise ValueError("Choose a single comparison")
    method = (
        "parallel"
        if parallel
        else "selective"
        if selective
        else "detail"
        if detail
        else "openings"
        if openings
        else "paint"
    )
    destination = folder / method
    if destination.exists():
        return False
    if parallel:
        from .parallel_guard import level as parallel_level
    if selective:
        from .paint_veto import level as veto_level

        prior = read_verified_export(folder / "paint")["paint_variant"]
        previous = prior["levels"]
        if (
            prior.get("approved")
            or len(previous) != 3
            or any(row.get("exported") != "anchored" for row in previous)
        ):
            return False
    if openings:
        previous = read_verified_export(folder / "paint")["paint_variant"]["levels"]
        if len(previous) != 3 or previous[0].get("near_prior", 0) < 1000:
            return False
    meta = read_verified_export(folder)
    if detail:
        from .detail_guard import DetailTrial, eligible, trial

        if not eligible(meta):
            return False
        evaluator = DetailTrial()
    settings = meta.get("settings", {})
    if (
        settings.get("engine") != "hunyuan-mv"
        or meta.get("export_mode") != "game"
        or settings.get("normal_maps")
        or settings.get("head_quality_cycle")
    ):
        return False
    levels = meta.get("lods", [])
    if len(levels) != 3:
        return False
    labels = ["model", "model-lod1", "model-lod2"]
    if not all(
        (folder / "diagnostics" / (stem + "-conflicts.png")).exists() for stem in labels
    ):
        return False
    review = []
    with tempfile.TemporaryDirectory(dir=folder.parent) as temp:
        stage = Path(temp) / "variant"
        shutil.copytree(
            folder,
            stage,
            ignore=shutil.ignore_patterns(
                "paint",
                "parallel",
                "aspect",
                "selective",
                "openings",
                "detail",
                "*.log",
                "godot.ok",
                "comparison.png",
                "review.json",
                "result.json",
                "*.npz",
                "job.json",
                "observations.json",
                "progress.json",
                "godot-asset.zip",
            ),
        )
        for index, (level, stem) in enumerate(zip(levels, labels, strict=True)):
            if notify:
                notify(index)
            stats, variants = (
                parallel_level(folder, stem, rejection)
                if parallel
                else veto_level(folder, stem, previous[index])
                if selective
                else evaluator.level(folder, stem)
                if detail
                else (
                    proposals(folder, stem, palette=True)
                    if openings
                    else proposals(folder, stem)
                )
            )
            if not stats:
                return False
            chosen = (
                stats["selected"]
                if selective or parallel
                else "detail"
                if detail
                else "anchored"
            )
            if chosen == "anchored" and stats["selected"] in (
                "tracked",
                "filtered",
                "source_guard",
            ):
                chosen = stats["selected"]
            if detail:
                if not trial(stats["orthographic"]):
                    return False
            elif (
                np.mean(stats["scores"][chosen], axis=0)[0]
                >= np.mean(stats["scores"]["original"], axis=0)[0]
            ):
                chosen = stats["selected"]
            if openings:
                if not opening_trial(stats, previous[index]["exported"]):
                    return False
                chosen = "openings"
            stats["exported"] = chosen
            stats["approved"] = (
                not detail
                and not parallel
                and stats["selected"] == chosen
                and chosen != "original"
            )
            review.append(stats)
            if chosen == "original":
                continue
            new = variants[chosen]
            old = np.asarray(variants["original"])
            name = stem + ".glb"
            update(folder, stage, name, old, new)
            level["bytes"] = (stage / name).stat().st_size
            new.save(stage / (stem + "-texture.png"))
            if meta.get("motion", {}).get("accepted"):
                motion = meta["motion"]["levels"][index]
                clip = f"motion-{index}.glb"
                update(folder, stage, clip, old, new)
                if motion.get("proposal", {}).get("kind") == "wheels":
                    from .wheel_caps import inspect_paint

                    try:
                        check = inspect_paint(stage / clip, old, np.asarray(new))
                    except (ValueError, IndexError, TypeError):
                        check = dict(status="unverified")
                    stats["wheel_interior"] = check
                    if check["status"] != "stable":
                        stats["approved"] = False
                motion.update(
                    motion_sha256=digest(stage / clip), source=digest(stage / name)
                )
        if review[0]["exported"] == "original":
            return False
        report = dict(
            method=method if method != "paint" else "fill",
            approved=not selective and all(r["approved"] for r in review),
            levels=review,
            base_metrics="Before fill. Geometry, projections and motion diagnostics describe the original export.",
        )
        meta["paint_variant"] = report
        (stage / "metadata.json").write_text(
            json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf8"
        )
        quality = json.loads((stage / "quality-report.json").read_text(encoding="utf8"))
        quality["paint_variant"] = report
        (stage / "quality-report.json").write_text(
            json.dumps(quality, indent=2), encoding="utf8"
        )
        with (stage / "GODOT.md").open("a", encoding="utf8") as f:
            f.write(
                "\nPintura alternativa com lacunas estimadas. Revise os contornos e as estampas antes de usar. Consulte paint_variant em quality-report.json.\n"
            )
        package_asset(stage)
        read_verified_export(stage)
        stage.rename(destination)
    return True
