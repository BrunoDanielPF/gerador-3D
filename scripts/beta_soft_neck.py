"""Evaluate uncut head turns on completed frozen models."""

import json
from beta_wheel_review import godot, HOME
import zipfile
import shutil
from scripts.beta_manifest import MANIFEST
from scripts.beta_run import ordered
from private_studio.soft_neck import locate, write
from private_studio.neck import detect
from PIL import Image
import trimesh

OUT = HOME.parent / "soft-neck"


def run():
    items = []
    report = {}
    (OUT / "source").mkdir(parents=True, exist_ok=True)
    cohort = ordered(json.loads(MANIFEST.read_text())["cases"])[:69]
    for row in cohort:
        j = HOME / "jobs" / row["id"]
        if not (j / "result.json").exists():
            raise ValueError(j.name)
        views = json.loads((j / "observations.json").read_text())["views"]
        mesh = trimesh.load(j / "model.glb", force="mesh", process=False)
        with Image.open(j / "references/front.png") as front:
            plan = locate(mesh, views, front)
        if not plan or detect(j):
            report[j.name] = None
            continue
        print(j.name, plan, flush=True)
        dest = OUT / j.name / "head"
        dest.mkdir(exist_ok=True, parents=True)
        for degrees in [6, 4, 3]:
            try:
                strain = [
                    write(j / (n + ".glb"), dest / f"motion-{i}.glb", plan, degrees)
                    for i, n in enumerate(["model", "model-lod1", "model-lod2"])
                ]
            except ValueError as e:
                print(e, flush=True)
                continue
            with zipfile.ZipFile(dest / "godot-asset.zip", "w") as z:
                for i in range(3):
                    z.write(dest / f"motion-{i}.glb", f"motion-{i}.glb")
            godot(dest.parent, "check_package_motion.gd", ["head"])
            report[j.name] = dict(plan=plan, degrees=degrees, strain=strain)
            shutil.copyfile(dest / "motion-0.glb", OUT / "source" / (j.name + ".glb"))
            items.append(
                dict(id=j.name, motion=True, unlit=True, size=0.85, height=0.53)
            )
            break
        else:
            report[j.name] = "rejected"
    (OUT / "report.json").write_text(json.dumps(report, indent=2))
    (OUT / "sources.json").write_text(json.dumps(items))
    if items:
        godot(OUT, "render_beta.gd", [], False)


if __name__ == "__main__":
    run()
