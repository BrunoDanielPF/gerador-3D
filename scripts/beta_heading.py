"""Compare heading on copies before attempting any change to a rig."""

from pathlib import Path
import sys
import json
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from private_studio.heading import inspect
from private_studio.silhouette import bake
from scripts.beta_manifest import HOME, ROOT, MANIFEST, sha
from scripts.beta_run import ordered
from scripts.beta_wheel_review import godot
from scripts.check_silhouette import read, score, tile
from app.asset_attributes import load_paint_mesh

OUT = HOME.parent / "heading"


def trial(folder, mesh):
    key = folder.name
    base = OUT / key
    (base / "source").mkdir(exist_ok=True, parents=True)
    items = []
    for name, sign in [("fixed", 1), ("opposite", -1)]:
        shape = mesh.copy()
        shape.vertices = (mesh.vertices - mesh.bounds.mean(0)) * [
            sign,
            1,
            sign,
        ] + mesh.bounds.mean(0)
        painted, _ = bake(shape, folder, mesh.visual.material.baseColorTexture.width)
        painted.export(base / "source" / (name + ".glb"))
        items.append(dict(id=name, unlit=True))
    (base / "sources.json").write_text(json.dumps(items))
    godot(base, "render_beta.gd", [], False)
    atlases = [
        read(HOME, key),
        read(HOME / "review", key),
        read(base, "fixed"),
        read(base, "opposite"),
    ]
    board = Image.new("RGB", (840, 42 + 8 * 158), "white")
    d = ImageDraw.Draw(board)
    d.rectangle((0, 0, 840, 42), fill="#152c42")
    for j, title in enumerate(["Entrada", "Original", "Repintura", "Giro + repintura"]):
        d.text(
            (105 + j * 210, 21),
            title,
            font=ImageFont.load_default(19),
            fill="white",
            anchor="mm",
        )
    rows = []
    for i in range(8):
        images = [tile(a, i) for a in atlases]
        rows.append([score([images[0], p, p])[0] for p in images[1:]])
        for j, img in enumerate(images):
            pic = Image.fromarray(img)
            pic = pic.crop(pic.getchannel("A").getbbox())
            pic.thumbnail((202, 150), Image.Resampling.LANCZOS)
            board.paste(
                pic,
                (j * 210 + 105 - pic.width // 2, 42 + i * 158 + 79 - pic.height // 2),
                pic,
            )
        d.line((0, 41 + (i + 1) * 158, 840, 41 + (i + 1) * 158), fill="#bfcbd3")
    board.save(base / "comparison.png")
    return np.round(rows, 6).tolist()


def main():
    out = {}
    for row in ordered(json.loads(MANIFEST.read_text())["cases"])[:29]:
        key = row["id"]
        folder = HOME / "jobs" / key
        source = folder / "model.glb"
        if (
            sha(source)
            != json.loads((folder / "result.json").read_text())["model_sha256"]
        ):
            raise ValueError(key)
        mesh = load_paint_mesh(source)
        record = inspect(mesh, folder)
        if record["suspect"]:
            record["godot"] = trial(folder, mesh)
        out[key] = record
    (ROOT / "docs/experimentos/heading.json").write_text(
        json.dumps(out, indent=2) + "\n"
    )


if __name__ == "__main__":
    main()
