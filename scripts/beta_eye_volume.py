"""Replay the same UVs on two head fits, including a no-ink control."""

from pathlib import Path
import json
import sys


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_exposure import (
    OUT as PRIOR,
    CASES,
    ROOT,
    load_paint_mesh,
    detect,
    references,
    align,
    godot,
)
from scripts.beta_orbit_fit import export_field
from private_studio.eye_volume import estimate, deform, transport_frame
from private_studio.orbit_fit import validate

OUT = PRIOR.parent / "eye-volume"
FILES = ["model.glb", "model-lod1.glb", "model-lod2.glb"]


def run():
    items = []
    records = {}
    src = OUT / "source"
    src.mkdir(exist_ok=True, parents=True)
    previous = json.loads((PRIOR / "plan.json").read_text())
    for k, name in CASES.items():
        row = records[k] = {}
        if "skip" in previous[k]:
            row["skip"] = "no paired arcs"
            continue
        folder = ROOT / "data/models" / name
        meshes = [load_paint_mesh(PRIOR / k / "guarded" / file) for file in FILES]
        t = {}
        cameras = align(meshes[0], folder, 512, transforms=t)
        plan = estimate(
            previous[k]["options"]["guarded"]["anchors"],
            detect(references(folder)),
            t,
            {r: c[0] for r, c in cameras.items()},
        )
        if not plan:
            row["skip"] = "no consistent fit"
            continue
        row["plan"] = plan
        for gain in [0.65, 0.55, 0.45, 0.4, 0.35, 0.3, 0.25, 0.2, 0.15, 0.1]:
            try:
                for mesh in meshes:
                    for partial in (True, False):
                        validate(
                            mesh.vertices,
                            deform(mesh.vertices, plan, gain, partial).astype("f"),
                            mesh.faces,
                        )
            except ValueError:
                continue
            break
        else:
            row["skip"] = "distortion"
            continue
        row["gain"] = gain
        print(k, gain, flush=True)
        for i, file in enumerate(FILES):
            for mode in ["depth", "joint"]:

                def warp(xyz):
                    return deform(xyz, plan, gain, mode == "depth")

                for paint in ["guarded", "clean"]:
                    tag = f"{k}-{mode}-{paint}-{i}"
                    row[tag] = export_field(
                        PRIOR / k / paint / file,
                        src / (tag + ".glb"),
                        lambda mesh: warp(mesh.vertices),
                        lambda *args: transport_frame(*args, warp),
                    )
                    items.append(dict(id=tag, unlit=True))
    (OUT / "sources.json").write_text(json.dumps(items))
    (OUT / "plan.json").write_text(json.dumps(records))
    if items:
        godot(OUT, "render_beta.gd", [], False)


if __name__ == "__main__":
    run()
