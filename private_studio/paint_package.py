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


def build_variant(folder, notify=None):
    folder = Path(folder)
    destination = folder / "paint"
    if destination.exists():
        return False
    meta = read_verified_export(folder)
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
            stats, variants = proposals(folder, stem)
            if not stats:
                return False
            chosen = "anchored"
            if (
                np.mean(stats["scores"][chosen], axis=0)[0]
                >= np.mean(stats["scores"]["original"], axis=0)[0]
            ):
                chosen = stats["selected"]
            stats["exported"] = chosen
            stats["approved"] = stats["selected"] == chosen and chosen != "original"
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
                motion.update(
                    motion_sha256=digest(stage / clip), source=digest(stage / name)
                )
        if review[0]["exported"] == "original":
            return False
        report = dict(
            approved=all(r["approved"] for r in review),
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
