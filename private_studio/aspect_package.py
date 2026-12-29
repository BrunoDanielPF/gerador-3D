"""Optional full game export. Scores come only from input images and projected surfaces."""

from pathlib import Path
import shutil
import json
import tempfile
import numpy as np
from PIL import Image
from app.asset_attributes import load_paint_mesh
from app.mesh import package_asset, collision_hull
from app.model_job_state import read_verified_export
from app.rigid_parts import digest
from .aspect_fit import static_copy
from .aspect_review import sample, verdict
from .chassis_fit import transform, export as adjust_clip
from .diagonal_fill import parallel_cameras, project
from .paint_package import update
from .tire import NAMES
from .wheel_caps import inspect_paint


def scene(source, dest, plan):
    prefix, separator, body = source.read_text(encoding="utf8").partition(
        "configuration = "
    )
    config = json.loads(body)
    for name, shapes in config["shapes"].items():
        for shape in shapes:
            center = np.asarray(shape["center"], float)
            if name == "Body":
                half = np.asarray(shape["size"], float) / 2
                corners = transform(
                    np.stack((center - half, center + half)),
                    plan["scale"],
                    plan["roof"],
                )
                shape.update(
                    center=corners.mean(0).tolist(), size=np.ptp(corners, 0).tolist()
                )
            elif name.startswith("Wheel") and np.allclose(center, 0):
                shape["height"] *= plan["scale"][0]
            else:
                raise ValueError("Unsupported collision layout")
    dest.write_text(prefix + separator + json.dumps(config) + "\n", encoding="utf8")


def previews(mesh, cameras, folder, stage):
    # Near-parallel perspective for the web viewer only.
    center = mesh.bounds.mean(0)
    distance = 20 * mesh.extents.max()
    images, views = {}, {}
    for role, (_, _, matrix) in cameras.items():
        direction = -matrix[2, :3] / np.linalg.norm(matrix[2, :3])
        span = np.ptp(
            mesh.vertices
            @ (matrix[:2, :3] / np.linalg.norm(matrix[:2, :3], axis=1)[:, None]).T,
            axis=0,
        ).max()
        views[role] = dict(
            position=(center + distance * direction).tolist(),
            target=center.tolist(),
            fov=float(np.degrees(2 * np.arctan(0.6 * span / distance))),
            projection_enabled=False,
        )
        images[role] = f"reference-{role}.png"
        shutil.copyfile(folder / "references" / (role + ".png"), stage / images[role])
    return dict(reference_images=images, reference_cameras=views)


def build(folder, notify=None):
    folder = Path(folder)
    original = read_verified_export(folder)
    dest = folder / "aspect"
    opts = original["settings"]
    if (
        dest.exists()
        or original["export_mode"] != "game"
        or opts.get("engine") != "hunyuan-mv"
        or opts.get("normal_maps")
        or opts.get("head_quality_cycle")
        or len(original["lods"]) != 3
    ):
        return dict(reason="profile")
    moving = original.get("motion", {}).get("accepted", False)
    if moving and any(
        level["proposal"]["kind"] != "wheels"
        or set(level["proposal"]["pivots"]) != NAMES
        for level in original["motion"]["levels"]
    ):
        return dict(reason="rig")
    with tempfile.TemporaryDirectory(dir=folder.parent) as tmp:
        work = Path(tmp)
        stage = work / "package"
        stage.mkdir()
        meta = {
            k: original[k]
            for k in (
                "format",
                "generator",
                "up_axis",
                "units",
                "export_mode",
                "mesh_reduction_applied",
                "triangle_budget",
                "source_triangles",
                "flat_shading",
                "colors",
                "godot_scene",
                "settings",
                "reference_images",
                "input_contract",
                "generation_seconds",
                "gpu",
                "peak_vram_mb",
                "animations",
                "rigged",
            )
            if k in original
        }
        meta.update(lods=[], quality_report="quality-report.json")
        if moving:
            meta["motion"] = dict(accepted=True, levels=[])
        report = dict(method="aspect", approved=False, levels=[])
        plan = None
        for i, stem in enumerate(["model", "model-lod1", "model-lod2"]):
            if notify:
                notify(i)
            name = stem + ".glb"
            src = folder / name
            before = load_paint_mesh(src)
            old = np.asarray(before.visual.material.baseColorTexture.convert("RGB"))
            if moving:
                clip = f"motion-{i}.glb"
                plan = adjust_clip(folder / clip, work / clip, plan, folder)
                static_copy(src, work / name, folder, chassis=plan)
            else:
                plan = static_copy(src, work / name, folder, scale=plan)
            mesh = load_paint_mesh(work / name)
            cameras = parallel_cameras(mesh, folder)
            with Image.open(folder / "diagnostics" / (stem + "-conflicts.png")) as im:
                variants, stats = project(
                    mesh, cameras, np.asarray(im.convert("RGB")), spread=True
                )
            if stats["unlinked"]:
                return dict(reason="coverage", level=i)
            texture = variants["spread"]
            update(work, stage, name, old, texture)
            revised = load_paint_mesh(stage / name)
            prior = sample(before, folder)
            current = sample(revised, folder, cameras)
            reason = verdict(prior, current)
            if reason:
                return dict(reason=reason, level=i)
            row = dict(original=prior, adjusted=current, coverage=stats)
            report["levels"].append(row)
            texture.save(stage / (stem + "-texture.png"))
            meta["lods"].append(
                dict(
                    file=name,
                    texture=stem + "-texture.png",
                    triangles=len(mesh.faces),
                    vertices=len(mesh.vertices),
                    bytes=(stage / name).stat().st_size,
                    resolution=texture.width,
                )
            )
            if i == 0:
                meta.update(previews(mesh, cameras, folder, stage))
                hull = collision_hull(mesh)
                hull.export(stage / "collision.glb")
                meta.update(
                    bounds=mesh.bounds.tolist(),
                    size_m=float(mesh.extents.max()),
                    collision=dict(
                        file="collision.glb",
                        type="convex approximation",
                        triangles=len(hull.faces),
                    ),
                )
            if moving:
                update(work, stage, clip, old, texture)
                check = inspect_paint(stage / clip, old, np.asarray(texture))
                row["wheel_interior"] = check
                if check["status"] != "stable":
                    return dict(reason="interior", level=i)
                scene_name = f"motion-{i}.tscn"
                scene(folder / scene_name, stage / scene_name, plan)
                meta["motion"]["levels"].append(
                    dict(
                        file=clip,
                        scene=scene_name,
                        accepted=True,
                        triangles=original["motion"]["levels"][i]["triangles"],
                        source=digest(stage / name),
                        motion_sha256=digest(stage / clip),
                    )
                )
        for p in folder.iterdir():
            if p.is_file() and (
                p.name
                in (
                    "model.tscn",
                    "godot_vertex_colors.gd",
                    "motion_body.gd",
                    "reference.png",
                )
            ):
                shutil.copyfile(p, stage / p.name)
        report["transform"] = plan
        meta["paint_variant"] = report
        (stage / "metadata.json").write_text(
            json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf8"
        )
        (stage / "quality-report.json").write_text(
            json.dumps(report, indent=2), encoding="utf8"
        )
        (stage / "GODOT.md").write_text(
            "Comparação experimental de proporções e pintura. Confira os detalhes nas oito vistas e os três níveis. Importe model.tscn e use collision.glb como aproximação convexa.\n",
            encoding="utf8",
        )
        package_asset(stage)
        read_verified_export(stage)
        stage.rename(dest)
    return dict(available=True)
