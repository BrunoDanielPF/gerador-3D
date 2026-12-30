"""Compare original and private copies of a wheel animation in Godot."""

import json
import os
import sys
import shutil
import subprocess
import zipfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_manifest import ROOT, HOME
from app.model_job_state import read_verified_export


def godot(base, script, args, headless=True, *, force_draw=False):
    mode = (
        ["--headless"]
        if headless
        else ["--resolution", "48x48", "--position", "-1000,-1000"]
    )
    env = os.environ.copy()
    env.pop("FORMA_FORCE_DRAW", None)
    if force_draw:
        if headless or script != "render_beta.gd":
            raise ValueError("Expected a rendering viewport")
        mode.insert(0, "--disable-render-loop")
        env["FORMA_FORCE_DRAW"] = "1"
    subprocess.run(
        [
            shutil.which("godot_console"),
            *mode,
            "--audio-driver",
            "Dummy",
            "--path",
            HOME / "godot",
            "--script",
            ROOT / "scripts" / script,
            "--",
            base,
            *args,
        ],
        check=True,
        env=env,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def stage(base, folders, rig="car"):
    (base / "source").mkdir(exist_ok=True, parents=True)
    items = []
    for name, folder in folders.items():
        meta = read_verified_export(folder)
        if not meta["motion"]["accepted"]:
            raise ValueError(name)
        stage = base / name / rig
        stage.mkdir(exist_ok=True, parents=True)
        package = stage / "godot-asset.zip"
        shutil.copyfile(folder / package.name, package)
        godot(stage.parent, "check_package_motion.gd", [rig])
        with zipfile.ZipFile(package) as z:
            for i in range(3):
                clip = "motion-%d.glb" % i
                if z.read(clip) != (folder / clip).read_bytes():
                    raise ValueError(clip)
            (base / "source" / (name + ".glb")).write_bytes(z.read("motion-0.glb"))
        items.append(dict(id=name, motion=True, unlit=True))
    (base / "sources.json").write_text(json.dumps(items))
    godot(base, "render_beta.gd", [], False)


def frames(base, names):
    rows = []
    # One fixed crop per camera, shared across the full cycle and both variants.
    for i in range(24):
        row = []
        for key in names:
            with Image.open(base / "renders" / (key + f"-{i:02d}.png")) as atlas:
                row.append(
                    [
                        atlas.crop((x * 384, y * 384, (x + 1) * 384, (y + 1) * 384))
                        for y in range(2)
                        for x in range(4)
                    ]
                )
        rows.append(row)
    bounds = []
    for i in range(8):
        boxes = np.array(
            [tiles[i].getchannel("A").getbbox() for row in rows for tiles in row]
        )
        bounds.append((*boxes[:, :2].min(0), *boxes[:, 2:].max(0)))
    return [
        [[tile.crop(box) for tile, box in zip(tiles, bounds)] for tiles in row]
        for row in rows
    ]


def report(base, rows):
    out = []
    for row in rows:
        frame = Image.new("RGB", (660, 460), "#edf3f6")
        draw = ImageDraw.Draw(frame)
        draw.rectangle((0, 0, 660, 48), fill="#15314b")
        for col, tiles in enumerate(row):
            draw.text(
                (165 + 330 * col, 24),
                ["Original", "Teste privado"][col],
                fill="white",
                anchor="mm",
                font=ImageFont.load_default(21),
            )
            for j, role in enumerate([1, 2, 5]):
                tile = tiles[role].copy()
                tile.thumbnail((314, 130), Image.Resampling.LANCZOS)
                frame.paste(
                    tile,
                    (
                        165 + 330 * col - tile.width // 2,
                        118 + j * 136 - tile.height // 2,
                    ),
                    tile,
                )
        out.append(frame)
    palette = Image.fromarray(np.vstack([np.asarray(f) for f in out[::6]])).quantize(
        256
    )
    final = [im.quantize(palette=palette, dither=Image.Dither.NONE) for im in out]
    final[0].save(
        base / "comparison.gif",
        save_all=True,
        append_images=final[1:],
        duration=100,
        loop=0,
    )
    board = Image.new("RGB", (8 * 220, 4 * 128), "white")
    for i, row in enumerate(rows[::6]):
        for j, tile in enumerate(row[0]):
            tile = tile.copy()
            tile.thumbnail((218, 126))
            board.paste(
                tile,
                (j * 220 + 110 - tile.width // 2, i * 128 + 64 - tile.height // 2),
                tile,
            )
    board.save(base / "poses.png")


def summarize(base, folders):
    result = {}
    for label, folder in folders.items():
        meta = read_verified_export(folder)
        counts = []
        for i in range(3):
            path = base / label / "car" / f"poses-{i}.json"
            poses = json.loads(path.read_text())
            if len(poses) != 33:
                raise ValueError("Incomplete playback")
            counts.append(len(poses))
        result[label] = dict(
            poses=counts,
            tires=meta["motion"].get("tires"),
            paint_approved=meta.get("paint_variant", {}).get("approved"),
        )
    with Image.open(base / "comparison.gif") as gif:
        if gif.n_frames != 24:
            raise ValueError("Incomplete comparison")
        for i in range(gif.n_frames):
            gif.seek(i)
            gif.load()
    (ROOT / "docs/experimentos/taxi-motion.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    from private_studio.multiview import recover
    from private_studio.paint_package import build_variant
    from scripts.beta_manifest import sha

    base = HOME.parent / "taxi" / "audit"
    folders = {
        "original": HOME / "jobs/cars__Taxi",
        "private": base.parent / "car" / "paint",
    }
    dest = folders["private"].parent
    if not dest.exists():
        shutil.copytree(folders["original"], dest)
    for name in ("model.glb", "model-lod1.glb", "model-lod2.glb"):
        if sha(dest / name) != sha(folders["original"] / name):
            raise ValueError("The development copy differs from the frozen input")
    if not folders["private"].exists():
        recover(dest)
        if not build_variant(dest):
            raise ValueError("No alternative available")
    stage(base, folders)
    report(base, frames(base, folders))
    summarize(base, folders)
