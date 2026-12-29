"""Validate radial and open-bottom cavities against the same rotating wheels."""

import sys
import json
import shutil
from pathlib import Path
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_wheel_caps import (
    OUT,
    HOME,
    ROOT,
    CARS,
    STEMS,
    cap_uv,
    load_paint_mesh,
    isolate,
    palette,
    read_verified_export,
    godot,
    evaluate,
)
from private_studio.wheel_well import recess
from scripts.beta_aspect_motion import wheels


def run(key, flag):
    folder = OUT / key
    base = folder / ("arch" if flag else "swept")
    job = HOME / "jobs" / key
    pack = base / "car"
    for p in [pack, base / "source"]:
        p.mkdir(exist_ok=True, parents=True)
    levels = read_verified_export(job)["motion"]["levels"]
    colors = [palette(job, r["proposal"]) for r in levels]
    supported = all(c is not None for c in colors)
    counts = []
    for i, stem in enumerate(STEMS):
        name = f"motion-{i}.glb"
        src = folder / ("combined" if supported else "paint") / name
        uv = cap_uv(load_paint_mesh(job / (stem + ".glb")).visual.material, "wheels")
        swatch = [uv[0], 1 - uv[1]]
        try:
            info = recess(src, base / name, swatch, open_base=flag)
        except ValueError as exc:
            if str(exc) not in {
                "Split component",
                "Significant part removed",
                "Cavity changed connectivity or volume",
            }:
                raise
            return dict(blocked=str(exc), level=i, previous=counts)
        if wheels(src) != wheels(base / name):
            raise ValueError("Wheel changed")
        counts.append(info)
    if not supported:
        return dict(blocked="palette", previous=counts)
    with ZipFile(pack / "godot-asset.zip", "w") as z:
        for i, stem in enumerate(STEMS):
            name = f"motion-{i}.glb"
            uv = cap_uv(
                load_paint_mesh(job / (stem + ".glb")).visual.material, "wheels"
            )
            isolate(base / name, pack / name, [uv[0], 1 - uv[1]], colors[i])
            z.write(pack / name, name)
    godot(base, "check_package_motion.gd", ["car"])
    for i in range(3):
        pose = f"poses-{i}.json"
        if (pack / pose).read_bytes() != (folder / "combined/car" / pose).read_bytes():
            raise ValueError("Pose drift")
    shutil.copyfile(pack / "motion-0.glb", base / "source/after.glb")
    (base / "sources.json").write_text(
        json.dumps([dict(id="after", motion=True, unlit=True)])
    )
    godot(base, "render_beta.gd", [], False)
    return evaluate(key, base, folder / "combined/renders", counts, True)


if __name__ == "__main__":
    records = {}
    for key in CARS:
        records[key] = {}
        for flag in (False, True):
            result = run(key, flag)
            records[key]["arch" if flag else "swept"] = result
            print(key, flag, result.get("rgb", result.get("blocked")), flush=True)
    (ROOT / "docs/experimentos/wheel-well.json").write_text(
        json.dumps(records, indent=2) + "\n"
    )
