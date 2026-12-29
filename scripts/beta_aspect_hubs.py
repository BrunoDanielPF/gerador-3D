"""Separate wheel paint after fitting the body and compare all animated views."""

import sys
import json
import struct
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
    godot,
    image_and_buffer,
    read_verified_export,
)
from scripts.beta_aspect_motion import wheels, frames, report
from private_studio.tread import palette, separate


def probe(source, dest):
    raw = source.read_bytes()
    size = int.from_bytes(raw[12:16], "little")
    doc = json.loads(raw[20 : 20 + size])
    doc["materials"][1]["pbrMetallicRoughness"] = {"baseColorFactor": [0, 1, 1, 1]}
    body = json.dumps(doc).encode()
    body += b" " * (-len(body) % 4)
    rest = raw[20 + size :]
    dest.write_bytes(
        struct.pack(
            "<4sIIII", b"glTF", 2, 20 + len(body) + len(rest), len(body), 0x4E4F534A
        )
        + body
        + rest
    )


def comparison(key):
    base = OUT / key / "complete"
    renders = base / "renders"
    renders.mkdir(parents=True, exist_ok=True)
    for layer, label in [("animation", "before"), ("hubs", "after")]:
        for i in range(24):
            frame = f"{label}-{i:02d}.png"
            shutil.copyfile(OUT / key / layer / "renders" / frame, renders / frame)
    report(base, frames(base, ["before", "after"]))


def run(key, *, inner=False):
    job = HOME / "jobs" / key
    levels = read_verified_export(job)["motion"]["levels"]
    colors = [palette(job, lod["proposal"]) for lod in levels]
    if any(c is None for c in colors):
        return dict(accepted=False, reason="palette")
    thickness = None
    if inner:
        from private_studio.wheel_width import estimates
        from app.asset_attributes import load_paint_mesh

        thickness = max(estimates(job)) * float(
            np.ptp(load_paint_mesh(OUT / key / "paint/model.glb").vertices[:, 0])
        )
    base = OUT / key / ("inner" if inner else "hubs")
    src = base / "source"
    pack = base / "car"
    paint = OUT / key / "paint"
    for folder in [src, pack]:
        folder.mkdir(exist_ok=True, parents=True)
    records = []
    with ZipFile(pack / "godot-asset.zip", "w") as z:
        for i, color in enumerate(colors):
            name = f"motion-{i}.glb"
            stats = separate(
                paint / name,
                pack / name,
                color,
                thickness=thickness,
                hub_source=image_and_buffer(job / name)[0],
            )
            if not stats or wheels(paint / name) != wheels(pack / name):
                raise ValueError("Wheel rebuild failed")
            records.append(stats)
            z.write(pack / name, name)
    godot(base, "check_package_motion.gd", ["car"])
    for i in range(3):
        name = f"poses-{i}.json"
        if (pack / name).read_bytes() != (
            OUT / key / "animation/after/car" / name
        ).read_bytes():
            raise ValueError("Changed poses")
    shutil.copyfile(pack / "motion-0.glb", src / "after.glb")
    previous = OUT / key / "hubs/car" if inner else paint
    shutil.copyfile(previous / "motion-0.glb", src / "before.glb")
    probe(pack / "motion-0.glb", src / "probe.glb")
    (base / "sources.json").write_text(
        json.dumps(
            [dict(id=k, motion=True, unlit=True) for k in ["before", "after", "probe"]]
        )
    )
    godot(base, "render_beta.gd", [], False)
    changed = outside = 0
    for i in range(24):
        a, b, c = [
            np.asarray(
                Image.open(base / "renders" / f"{k}-{i:02d}.png").convert("RGBA")
            )
            for k in ("before", "after", "probe")
        ]
        if not np.array_equal(a[:, :, 3], b[:, :, 3]):
            raise ValueError("Silhouette changed")
        delta = np.abs(a.astype(np.int16) - b).max(2) > 10
        changed += int(delta.sum())
        outside += int((delta & (a == c).all(2)).sum())
    report(base, frames(base, ["before", "after"]))
    return dict(
        accepted=bool(changed and not outside),
        levels=records,
        changed=changed,
        outside=outside,
    )


if __name__ == "__main__":
    inner = "--inner" in sys.argv
    out = {}
    for k in CARS:
        out[k] = run(k, inner=inner)
        if out[k]["accepted"] and not inner:
            comparison(k)
        print(k, out[k]["accepted"], flush=True)
    result = "aspect-inner" if inner else "aspect-hubs"
    (ROOT / f"docs/experimentos/{result}.json").write_text(
        json.dumps(out, indent=2) + "\n"
    )
