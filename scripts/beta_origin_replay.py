"""Rebake existing geometry to verify the new provenance channel without inference."""

from pathlib import Path
import json
import sys
import shutil
import numpy as np
from PIL import Image
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_reserve import OUT, HOME, ROOT, ANGLES
from app.asset_attributes import load_paint_mesh
from app.reference_views import ReferenceSetBaker
from app.mesh import export_asset
from private_studio.silhouette import align
from private_studio.paint import proposals


def replay(key):
    source = HOME / key
    folder = OUT / "replay" / key
    folder.mkdir(exist_ok=True, parents=True)
    shutil.copytree(source / "references", folder / "references", dirs_exist_ok=True)
    mesh = load_paint_mesh(source / "model.glb")
    cameras = align(mesh, folder, 512)
    rotation = trimesh.transformations.rotation_matrix(-np.pi / 2, [1, 0, 0])
    raw = trimesh.Trimesh(mesh.vertices, mesh.faces, process=True)
    raw.apply_transform(rotation.T)
    raw.visual.vertex_colors = [150, 150, 150, 255]
    views = {}
    for role, (matrix, ref) in cameras.items():
        eye = (mesh.bounds.mean(0) - matrix[2, :3] * 1e5) @ rotation[:3, :3]
        cam = dict(
            position=eye.tolist(),
            target=raw.bounds.mean(0).tolist(),
            projection_enabled=True,
        )
        views[role] = (Image.fromarray(ref), cam, matrix @ rotation)
    baker = ReferenceSetBaker(raw, views, 512)
    refs = {
        r: np.asarray(Image.open(folder / f"references/{r}.png").convert("RGBA"))
        for r in ANGLES
    }
    baker.projection_inputs = (refs, dict(views={r: [] for r in ANGLES}))
    meta = export_asset(raw, folder, len(raw.faces), 2.0, False, appearance=baker)
    lod = meta["lods"][0]
    stats, textures = proposals(folder, "model")
    result = dict(
        origin=lod["paint_origin"],
        projection=lod["regional_projection"].get("selected"),
        selected=stats["selected"],
        scores=stats["scores"],
    )
    if "tracked" in textures:
        mask = np.asarray(Image.open(folder / lod["paint_origin"]["file"]))
        a, b = [np.asarray(textures[key]) for key in ("anchored", "tracked")]
        changed = np.any(a != b, axis=2)
        if (changed & (mask == 255)).any():
            raise ValueError("Changed original fill")
        result["tracked_changes"] = int((changed & (mask == 128)).sum())
    print(key, result["origin"], result["projection"], result["selected"], flush=True)
    return result


if __name__ == "__main__":
    output = {}
    for key in ["cars__Cop", "rpgcharacters__Monk"]:
        output[key] = replay(key)
        (ROOT / "docs/experimentos/origin-replay.json").write_text(
            json.dumps(output, indent=2) + "\n"
        )
