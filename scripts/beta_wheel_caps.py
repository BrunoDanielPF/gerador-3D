"""Check separate wheel interior material without changing geometry or pose."""

import json
import shutil
import sys
from pathlib import Path
from zipfile import ZipFile
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_aspect_levels import (
    HOME,
    ROOT,
    OUT,
    CARS,
    STEMS,
    read_verified_export,
    godot,
)
from scripts.beta_aspect_motion import frames, report
from scripts.beta_wheel_width import measure_region
from scripts.beta_aspect_fit import input_brightness, views, read
from private_studio.tread import palette
from private_studio.wheel_caps import isolate
from app.rigid_parts import cap_uv
from app.asset_attributes import load_paint_mesh


def run(k, *, combined=False):
    j = HOME / "jobs" / k
    folder = OUT / k
    base = folder / ("combined" if combined else "caps")
    levels = read_verified_export(j)["motion"]["levels"]
    colors = [palette(j, row["proposal"]) for row in levels]
    if any(c is None for c in colors):
        return dict(blocked="palette")
    pack = base / "car"
    for p in [pack, base / "source"]:
        p.mkdir(exist_ok=True, parents=True)
    counts = []
    with ZipFile(pack / "godot-asset.zip", "w") as z:
        for i, name in enumerate(STEMS):
            uv = cap_uv(load_paint_mesh(j / (name + ".glb")).visual.material, "wheels")
            clip = f"motion-{i}.glb"
            src = folder / "hubs/car" / clip
            if combined:
                from private_studio.wheel_width import narrow, estimates

                width = max(estimates(j)) * np.ptp(
                    load_paint_mesh(folder / "paint/model.glb").vertices[:, 0]
                )
                src = base / clip
                narrow(folder / "inner/car" / clip, src, width)
            counts.append(
                isolate(
                    src,
                    pack / clip,
                    [uv[0], 1 - uv[1]],
                    colors[i],
                )
            )
            z.write(pack / clip, clip)
    godot(base, "check_package_motion.gd", ["car"])
    for i in range(3):
        f = f"poses-{i}.json"
        if (pack / f).read_bytes() != (folder / "hubs/car" / f).read_bytes():
            raise ValueError("Pose changed")
    shutil.copyfile(pack / "motion-0.glb", base / "source/after.glb")
    (base / "sources.json").write_text(
        json.dumps([dict(id="after", motion=True, unlit=True)])
    )
    godot(base, "render_beta.gd", [], False)
    return evaluate(k, base, folder / "hubs/renders", counts, combined)


def evaluate(k, base, previous, counts, combined):
    refs = []
    for tile in views(read(HOME, k)):
        ref = np.asarray(
            Image.fromarray(input_brightness(tile)).resize(
                (384, 384), Image.Resampling.LANCZOS
            )
        )
        y = np.where(ref[:, :, 3] > 127)[0]
        refs.append((ref, np.indices((384, 384))[0] >= y.max() - 0.2 * np.ptp(y)))
    values = []
    shape = []
    for i in range(24):
        shutil.copyfile(
            previous / f"after-{i:02d}.png",
            base / "renders" / f"before-{i:02d}.png",
        )
        a, b = [
            np.asarray(
                Image.open(base / "renders" / f"{m}-{i:02d}.png").convert("RGBA")
            )
            for m in ["before", "after"]
        ]
        if not combined and not np.array_equal(a[:, :, 3], b[:, :, 3]):
            raise ValueError("Alpha changed")
        for v, (ref, band) in enumerate(refs):
            x, y = 384 * (v % 4), 384 * (v // 4)
            shape.append(
                [
                    measure_region(ref, t[y : y + 384, x : x + 384], band)[0]
                    for t in [a, b]
                ]
            )
            values.append(
                [
                    measure_region(ref, t[y : y + 384, x : x + 384], band)[1]
                    for t in [a, b]
                ]
            )
    report(base, frames(base, ["before", "after"]))
    delta = np.diff(values, axis=1)
    return dict(
        counts=counts,
        **(dict(iou=np.mean(shape, 0).tolist()) if combined else {}),
        rgb=np.mean(values, 0).tolist(),
        better=int((delta < 0).sum()),
        worse=int((delta > 0).sum()),
        maximum=float(delta.max()),
    )


if __name__ == "__main__":
    combined = "--combined" in sys.argv
    records = {}
    for key in CARS:
        records[key] = run(key, combined=combined)
        print(key, records[key].get("rgb"), flush=True)
    result = "wheel-combined" if combined else "wheel-caps"
    (ROOT / f"docs/experimentos/{result}.json").write_text(
        json.dumps(records, indent=2) + "\n"
    )
