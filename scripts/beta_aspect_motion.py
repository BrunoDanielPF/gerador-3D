"""Reopen the wheel-safe repaints in Godot and verify animation and wheel profiles."""

import sys
import json
import shutil
from pathlib import Path
from zipfile import ZipFile
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_aspect_levels import (
    OUT,
    ROOT,
    HOME,
    CARS,
    STEMS,
    godot,
    image_and_buffer,
)
from scripts.beta_wheel_review import frames, report
from private_studio.tire import NAMES, array, gl, profile
from private_studio.chassis_fit import transform


def wheels(path):
    doc = gl.GLTF2.load(str(path))
    blob = doc.binary_blob()
    axes = {
        n.name[4:]: np.array(n.translation)
        for n in doc.nodes
        if n.name and n.name.startswith("BoneWheel")
    }
    result = {}
    for node in doc.nodes:
        if node.name not in NAMES:
            continue
        (prim,) = doc.meshes[node.mesh].primitives
        xyz = array(doc, blob, prim.attributes.POSITION, "<f4", 3)
        data = profile(xyz, axes[node.name])
        result[node.name] = {k: data[k] for k in ("radius", "runout", "gap")}
    if set(result) != NAMES:
        raise ValueError("Missing wheels")
    return result


def check(a, b, plan):
    if len(a) != 33 or len(b) != 33:
        raise ValueError("Pose count")
    for old, new in zip(a, b, strict=True):
        if set(old) != set(new) or len(old) != 5:
            raise ValueError("Changed bones")
        for bone, pose in old.items():
            target = transform(pose[3], plan["scale"], plan["roof"])
            if not np.allclose(
                target, new[bone][3], rtol=0, atol=1e-6
            ) or not np.allclose(pose[:3], new[bone][:3], rtol=0, atol=1e-6):
                raise ValueError("Changed animation")


def compare(key, plan):
    base = OUT / key / "animation"
    original = HOME / "jobs" / key
    paint = OUT / key / "paint"
    (base / "source").mkdir(exist_ok=True, parents=True)
    items = []
    for label, folder in [("before", original), ("after", paint)]:
        target = base / label / "car"
        target.mkdir(exist_ok=True, parents=True)
        with ZipFile(target / "godot-asset.zip", "w") as z:
            for i in range(3):
                name = f"motion-{i}.glb"
                z.write(folder / name, name)
        godot(base / label, "check_package_motion.gd", ["car"])
        shutil.copyfile(folder / "motion-0.glb", base / "source" / (label + ".glb"))
        items.append(dict(id=label, unlit=True, motion=True))
    stats = []
    for i, stem in enumerate(STEMS):
        name = f"motion-{i}.glb"
        check(
            *(
                json.loads((base / label / "car" / f"poses-{i}.json").read_text())
                for label in ("before", "after")
            ),
            plan,
        )
        before = wheels(original / name)
        if wheels(paint / name) != before:
            raise ValueError("Wheel shape changed")
        if not np.array_equal(
            image_and_buffer(paint / name)[0],
            image_and_buffer(paint / (stem + ".glb"))[0],
        ):
            raise ValueError("Inconsistent texture")
        stats.append(before)
    (base / "sources.json").write_text(json.dumps(items))
    godot(base, "render_beta.gd", [], False)
    rows = frames(base, ["before", "after"])
    report(base, rows)
    with Image.open(base / "comparison.gif") as gif:
        if gif.n_frames != 24:
            raise ValueError("Incomplete clip")
    return dict(poses=99, frames=24, wheels=stats)


if __name__ == "__main__":
    result = {}
    for key in CARS:
        plans = json.loads((OUT / "plans.json").read_text())
        result[key] = compare(key, plans[key])
        print(key, flush=True)
    (ROOT / "docs/experimentos/aspect-motion.json").write_text(
        json.dumps(result, indent=2) + "\n"
    )
