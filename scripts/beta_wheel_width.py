"""Isolate fixed floor fragments from rotating inner overhang."""

import sys
import json
import shutil
from pathlib import Path
from zipfile import ZipFile
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_aspect_levels import (
    OUT as BASE,
    HOME,
    CARS,
    read_verified_export,
    godot,
)
from scripts.beta_aspect_motion import wheels, frames, report
from private_studio.wheel_width import estimates, narrow
from private_studio.clearance import trim
from app.asset_attributes import load_paint_mesh
from scipy.ndimage import minimum_filter

OUT = BASE.parent / "wheel-width"


def swatch(folder, i):
    mesh = load_paint_mesh(folder / ("model" + (f"-lod{i}" if i else "") + ".glb"))
    tex = np.asarray(mesh.visual.material.baseColorTexture.convert("RGB"))
    # Use a measured dark interior patch of the body atlas for underside caps.
    dark = 255 - tex.max(2)
    y, x = np.unravel_index(minimum_filter(dark, 5).argmax(), dark.shape)
    return [(x + 0.5) / dark.shape[1], (y + 0.5) / dark.shape[0]]


def build(key):
    base = OUT / key
    job = HOME / "jobs" / key
    folder = BASE / key
    previous = folder / "hubs" / "car"
    if not previous.is_dir():
        previous = folder / "paint"
    plan = json.loads((BASE / "plans.json").read_text())[key]
    meta = read_verified_export(job)
    widths = estimates(job)
    width = max(widths) * np.ptp(
        load_paint_mesh(folder / "paint/model.glb").vertices[:, 0]
    )
    info = dict(widths=widths, width=float(width), wheels=[], floor=[])
    for name in ["source", "narrow", "floor", "both"]:
        (base / name / "car").mkdir(parents=True, exist_ok=True)
    for i in range(3):
        name = f"motion-{i}.glb"
        src = previous / name
        info["wheels"].append(narrow(src, base / "narrow/car" / name, width))
        if "blocked" not in info:
            params = meta["motion"]["levels"][i]["proposal"]["fit"]["parameters"].copy()
            params[0] *= plan["scale"][0]
            try:
                info["floor"].append(
                    trim(
                        src,
                        base / "floor/car" / name,
                        job,
                        params,
                        swatch(folder / "paint", i),
                    )
                )
            except ValueError as ex:
                if str(ex) not in (
                    "Invalid cap",
                    "Unsafe cut",
                    "Unrelated underbody geometry",
                    "Low chassis",
                ):
                    raise
                info["blocked"] = str(ex)
                continue
            narrow(base / "floor/car" / name, base / "both/car" / name, width)
    labels = ["narrow"] if "blocked" in info else ["narrow", "floor", "both"]
    shutil.copyfile(previous / "motion-0.glb", base / "source/original.glb")
    for label in labels:
        pack = base / label / "car"
        with ZipFile(pack / "godot-asset.zip", "w") as archive:
            for i in range(3):
                name = f"motion-{i}.glb"
                if wheels(previous / name) != wheels(pack / name):
                    raise ValueError("Wheel profile drift")
                archive.write(pack / name, name)
        godot(pack.parent, "check_package_motion.gd", ["car"])
        for i in range(3):
            name = f"poses-{i}.json"
            if (pack / name).read_bytes() != (
                folder / "animation/after/car" / name
            ).read_bytes():
                raise ValueError("Changed poses")
        shutil.copyfile(pack / "motion-0.glb", base / "source" / (label + ".glb"))
    info["labels"] = labels
    (base / "plan.json").write_text(json.dumps(info))
    (base / "sources.json").write_text(
        json.dumps([dict(id=k, motion=True, unlit=True) for k in ["original", *labels]])
    )
    godot(base, "render_beta.gd", [], False)
    report(base, frames(base, ["original", labels[-1]]))
    print(key, labels, flush=True)


def measure_region(ref, candidate, band):
    a = ref[:, :, 3] > 127
    b = candidate[:, :, 3] > 127
    union = (a | b) & band
    if not union.any():
        raise ValueError("Empty comparison")

    # RGB on a white ground. Include missed pixels and additions.
    def ground(pic):
        selected = pic[union].astype("f")
        return 255 + (selected[:, :3] - 255) * selected[:, 3:] / 255

    return float((a & b & band).sum() / union.sum()), float(
        np.abs(ground(ref) - ground(candidate)).mean()
    )


def audit(*,inner=False):
    from PIL import Image
    from scripts.beta_aspect_levels import ROOT, input_brightness, read, views

    result = {}
    for key in CARS:
        if inner:
            folder=BASE/key/"inner"
            trial=json.loads((ROOT/"docs/experimentos/aspect-inner.json").read_text())[key]
            if not trial["accepted"]:
                result[key]=dict(blocked=trial.get("reason","probe"))
                continue
            plan=dict(labels=["after"])
        else:
            folder=OUT/key
            plan=json.loads((folder/"plan.json").read_text())
        refs = []
        for tile in views(read(HOME, key)):
            ref = np.asarray(
                Image.fromarray(input_brightness(tile)).resize(
                    (384, 384), Image.Resampling.LANCZOS
                )
            )
            y = np.where(ref[:, :, 3] > 127)[0]
            band = np.indices((384, 384))[0] >= y.max() - 0.2 * np.ptp(y)
            refs.append((ref, band))
        fields = {}
        initial="before" if inner else "original"
        for label in [initial, *plan["labels"]]:
            batch = []
            for i in range(24):
                with Image.open(folder / "renders" / f"{label}-{i:02d}.png") as image:
                    tiles = (
                        np.asarray(image.convert("RGBA"))
                        .reshape(2, 384, 4, 384, 4)
                        .transpose(0, 2, 1, 3, 4)
                        .reshape(8, 384, 384, 4)
                    )
                batch.append(
                    [
                        measure_region(ref, tile, band)
                        for (ref, band), tile in zip(refs, tiles, strict=True)
                    ]
                )
            data = np.array(batch)
            if label == initial:
                control = data
            delta = (data - control) * [1, -1]
            fields[label] = dict(
                mean=data.mean((0, 1)).tolist(),
                by_view=data.mean(0).tolist(),
                improved=(delta > 0).sum((0, 1)).tolist(),
                worse=(delta < 0).sum((0, 1)).tolist(),
                worst=delta.min((0, 1)).tolist(),
            )
            print(key, label, fields[label]["mean"], fields[label]["worse"])
        result[key] = dict(plan=plan, band=fields)
    name="wheel-inner" if inner else "wheel-width"
    (ROOT / f"docs/experimentos/{name}.json").write_text(
        json.dumps(result, indent=2) + "\n"
    )


if __name__ == "__main__":
    inner="--inner" in sys.argv
    if not inner:
        for k in CARS:
            build(k)
    audit(inner=inner)
