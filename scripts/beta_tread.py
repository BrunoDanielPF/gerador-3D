"""Isolate wheel paint and inspect all three animation levels in Godot."""

from pathlib import Path
import sys
import json
import shutil
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_wheel_review import ROOT, HOME, stage, read_verified_export, frames
from app.mesh import package_asset
from app.rigid_parts import digest
from private_studio.tread import palette, separate
from private_studio.paint_package import image_and_buffer

OUT = HOME.parent / "tread"
SOURCES = {
    "taxi": HOME.parent / "taxi/car/paint",
    **{k: HOME.parent / "tire-packages" / k for k in ["cat", "capy", "car"]},
}


def build(source, folder):
    meta = read_verified_export(source)
    folder.mkdir(exist_ok=True, parents=True)
    for file in source.iterdir():
        if (
            file.is_file()
            and file.suffix in [".json", ".png", ".tscn", ".gd", ".md", ".glb"]
            and not file.name.startswith("motion-")
        ):
            shutil.copyfile(file, folder / file.name)
    results = []
    for i, row in enumerate(meta["motion"]["levels"]):
        color = palette(source, row["proposal"])
        if color is None:
            raise ValueError("Insufficient tire evidence")
        name = f"motion-{i}.glb"
        result = separate(source / name, folder / name, color)
        if not result:
            raise ValueError("No eligible tread")
        _, binary, accessors = image_and_buffer(source / name)
        raw = (folder / name).read_bytes()
        n = int.from_bytes(raw[12:16], "little")
        doc = json.loads(raw[20 : 20 + n])
        if not raw[28 + n :].startswith(binary) or doc["accessors"] != accessors:
            raise ValueError("Motion data changed")
        row["motion_sha256"] = digest(folder / name)
        results.append(result)
    meta["motion"]["tread_trial"] = results
    (folder / "metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf8")
    package_asset(folder)
    read_verified_export(folder)
    return results


def probe():
    from scripts.beta_wheel_review import godot
    import struct

    base = OUT / "probe"
    (base / "source").mkdir(exist_ok=True, parents=True)
    items = []
    for key in SOURCES:
        raw = (OUT / key / "pack/motion-0.glb").read_bytes()
        size = int.from_bytes(raw[12:16], "little")
        doc = json.loads(raw[20 : 20 + size])
        doc["materials"][1]["pbrMetallicRoughness"] = {"baseColorFactor": [0, 1, 1, 1]}
        body = json.dumps(doc).encode()
        body += b" " * (-len(body) % 4)
        rest = raw[20 + size :]
        (base / "source" / (key + ".glb")).write_bytes(
            struct.pack(
                "<4sIIII", b"glTF", 2, 20 + len(body) + len(rest), len(body), 0x4E4F534A
            )
            + body
            + rest
        )
        items.append(dict(id=key, motion=True, unlit=True))
    (base / "sources.json").write_text(json.dumps(items))
    godot(base, "render_beta.gd", [], False)


def closeups(report):
    # Fixed presentation crops only. The audit below always covers the entire atlas.
    centers = [(170, 238), (193, 294), (181, 294), (174, 242)]
    labels = ["Táxi", "Gato", "Capivara", "Viatura"]
    try:
        label = ImageFont.truetype("arial.ttf", 18)
        title = ImageFont.truetype("arial.ttf", 20)
    except OSError:
        labels[0] = "Taxi"
        label = ImageFont.load_default(18)
        title = ImageFont.load_default(20)
    boards = [Image.new("RGB", (660, 792), "#eef3f6") for _ in range(24)]
    for i, key in enumerate(SOURCES):
        x, y = centers[i]
        changed = outside = 0
        for t, board in enumerate(boards):
            draw = ImageDraw.Draw(board)
            draw.rectangle((0, 0, 660, 48), fill="#142c45")
            draw.text(
                (330, 62 + i * 186),
                labels[i],
                fill="#142c45",
                anchor="mm",
                font=label,
            )
            paths = [
                OUT / key / "renders" / f"{n}-{t:02d}.png" for n in ["before", "after"]
            ] + [OUT / "probe/renders" / f"{key}-{t:02d}.png"]
            data = []
            for j, path in enumerate(paths):
                draw.text(
                    (110 + j * 220, 24),
                    ["Antes", "Banda isolada", "Roda em azul"][j],
                    fill="white",
                    anchor="mm",
                    font=title,
                )
                with Image.open(path) as im:
                    data.append(np.asarray(im.convert("RGB")))
                    tile = im.crop((384 + x - 53, y - 39, 384 + x + 53, y + 39)).resize(
                        (212, 156), Image.Resampling.LANCZOS
                    )
                    board.paste(tile, (4 + 220 * j, 76 + i * 186), tile)
            a, b, c = data
            delta = np.abs(a.astype(np.int16) - b).max(2) > 10
            changed += int(delta.sum())
            outside += int((delta & (a == c).all(2)).sum())
        report[key].update(changed_pixels_gt10=changed, unchanged_by_probe=outside)
    pal = Image.fromarray(np.vstack([np.asarray(f) for f in boards[::6]])).quantize(256)
    final = [f.quantize(palette=pal, dither=Image.Dither.NONE) for f in boards]
    final[0].save(
        OUT / "rodas.gif", save_all=True, append_images=final[1:], duration=100, loop=0
    )
    boards[9].save(OUT / "rodas.png")


def main():
    report = {}
    boards = [Image.new("RGB", (660, 820), "#eef3f6") for _ in range(24)]
    for index, (key, source) in enumerate(SOURCES.items()):
        base = OUT / key
        results = build(source, base / "pack")
        folders = {"before": source, "after": base / "pack"}
        rig = key if key in ["cat", "capy"] else "car"
        stage(base, folders, rig)
        for level in range(3):
            a, b = [
                json.loads((base / name / rig / f"poses-{level}.json").read_text())
                for name in folders
            ]
            if a != b or len(a) != 33:
                raise ValueError("Pose drift")
        rows = frames(base, folders)
        drift = 0
        for t, (board, row) in enumerate(zip(boards, rows, strict=True)):
            for a, b in zip(*row):
                drift += int(
                    (np.array(a.getchannel("A")) != np.array(b.getchannel("A"))).sum()
                )
            draw = ImageDraw.Draw(board)
            y = 48 + index * 193
            draw.rectangle((0, 0, 660, 48), fill="#142c45")
            draw.line((0, y + 191, 660, y + 191), fill="#c8d1db")
            for col, tiles in enumerate(row):
                draw.text(
                    (165 + 330 * col, 24),
                    ["Antes", "Pneus separados"][col],
                    fill="white",
                    anchor="mm",
                    font=ImageFont.load_default(20),
                )
                tile = tiles[1].copy()
                tile.thumbnail((316, 180), Image.Resampling.LANCZOS)
                board.paste(
                    tile,
                    (165 + 330 * col - tile.width // 2, y + 96 - tile.height // 2),
                    tile,
                )
        print(key, drift, flush=True)
        report[key] = dict(levels=results, poses_equal=99, alpha_pixel_changes=drift)
    palette_im = Image.fromarray(
        np.vstack([np.asarray(f) for f in boards[::8]])
    ).quantize(256)
    final = [f.quantize(palette=palette_im, dither=Image.Dither.NONE) for f in boards]
    final[0].save(
        OUT / "comparison.gif",
        save_all=True,
        append_images=final[1:],
        duration=100,
        loop=0,
    )
    boards[4].save(OUT / "sample.png")
    probe()
    closeups(report)
    (ROOT / "docs/experimentos/tread.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    main()
