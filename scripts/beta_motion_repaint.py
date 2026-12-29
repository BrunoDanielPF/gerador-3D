"""Compare animation poses after a texture-only change, using private clip archives."""

from pathlib import Path
import sys
import json
from zipfile import ZipFile
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_ground import HOME, ROOT, load_paint_mesh, godot, sha
from scripts.beta_wheel_review import frames, report
from private_studio.support_lod import PaintTransfer
from private_studio.paint_package import update
from private_studio.silhouette import bake
from app.model_job_state import read_verified_export

OUT = HOME.parent / "motion-repaint"
KEYS = ["cars__Taxi", "cars__Cop", "cars__SUV", "publictransport__Ambulance"]


def run():
    records = {}
    for k in KEYS:
        job = HOME / "jobs" / k
        if not read_verified_export(job)["motion"]["accepted"]:
            raise ValueError(k)
        original = OUT / k / "before" / "car"
        revised = OUT / k / "after" / "car"
        original.mkdir(parents=True, exist_ok=True)
        revised.mkdir(parents=True, exist_ok=True)
        data = {}
        for i, stem in enumerate(["model", "model-lod1", "model-lod2"]):
            mesh = load_paint_mesh(job / (stem + ".glb"))
            old = np.asarray(
                mesh.visual.material.baseColorTexture.convert("RGB")
            ).copy()
            if i == 0:
                painted, data["coverage"] = bake(mesh, job)
                transfer = PaintTransfer(painted)
                tex = painted.visual.material.baseColorTexture
            else:
                data["distance" + str(i)] = transfer.apply(mesh)
                tex = mesh.visual.material.baseColorTexture
            clip = f"motion-{i}.glb"
            update(job, revised, clip, old, tex)
        for base, source in [(original, job), (revised, revised)]:
            with ZipFile(base / "godot-asset.zip", "w") as z:
                for i in range(3):
                    name = f"motion-{i}.glb"
                    z.write(source / name, name)
            godot(base.parent, "check_package_motion.gd", ["car"])
        for i in range(3):
            poses = f"poses-{i}.json"
            if len(json.loads((original / poses).read_text())) != 33 or sha(
                original / poses
            ) != sha(revised / poses):
                raise ValueError("Changed animation")
            data[poses] = sha(revised / poses)
        records[k] = data
        print(k, data["coverage"], flush=True)
    (ROOT / "docs/experimentos/motion-repaint.json").write_text(
        json.dumps(records, indent=2) + "\n"
    )


def preview(k):
    base = OUT / k
    src = base / "source"
    src.mkdir(exist_ok=True)
    names = ["before", "after"]
    for name, p in zip(names, [HOME / "jobs" / k, base / "after/car"], strict=True):
        (src / (name + ".glb")).write_bytes((p / "motion-0.glb").read_bytes())
    (base / "sources.json").write_text(
        json.dumps([dict(id=name, motion=True, unlit=True) for name in names])
    )
    godot(base, "render_beta.gd", [], False)
    rows = frames(base, names)
    for a, b in rows:
        for original, revised in zip(a, b, strict=True):
            if not np.array_equal(
                np.asarray(original)[:, :, 3], np.asarray(revised)[:, :, 3]
            ):
                raise ValueError("Changed silhouette")
    report(base, rows)


if __name__ == "__main__":
    run()
    for key in KEYS:
        preview(key)
