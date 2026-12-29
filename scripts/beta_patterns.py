"""Compare material transitions before and after diffusion against fixed originals."""

from pathlib import Path
import sys
import json
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_edge_audit import KEYS, HOME, ROOT, OUT, sha, measure, read, tile
from scripts.beta_wheel_review import godot
from private_studio.paint_package import update, image_and_buffer
from private_studio.paint import proposals

DEST = HOME.parent / "patterns"
METHODS = ["direct", "patterns"]


def prepare():
    items = []
    src = DEST / "source"
    src.mkdir(parents=True, exist_ok=True)
    for k in KEYS:
        job = HOME / "jobs" / k
        path = job / "model.glb"
        if sha(path) != json.loads((OUT / k / "measure.json").read_text())[
            "input"
        ] or sha(path) != sha(HOME / "review/source" / (k + ".glb")):
            raise ValueError("Control changed")
        stats, variants = proposals(job, "model", patterns=True)
        if not np.array_equal(
            image_and_buffer(OUT / k / "anchored/model.glb")[0],
            np.asarray(variants["anchored"]),
        ):
            raise ValueError("Baseline changed")
        for name in METHODS:
            tag = k + "-" + name
            stage = DEST / tag
            stage.mkdir(exist_ok=True)
            update(
                job, stage, path.name, np.asarray(variants["original"]), variants[name]
            )
            (src / (tag + ".glb")).write_bytes((stage / path.name).read_bytes())
            items.append(dict(id=tag, unlit=True))
        print(k, stats["confirmed_patterns"], stats["selected"], flush=True)
        (DEST / (k + ".json")).write_text(json.dumps(stats))
    (DEST / "sources.json").write_text(json.dumps(items))
    godot(DEST, "render_beta.gd", [], False)


def audit():
    result = {}
    board = Image.new("RGB", (800, 44 + 175 * len(KEYS)), "white")
    d = ImageDraw.Draw(board)
    d.rectangle((0, 0, 800, 44), fill="#193247")
    for j, label in enumerate(["Entrada", "Preenchimento", "Depois", "Antes"]):
        d.text(
            (100 + j * 200, 22),
            label,
            fill="white",
            font=ImageFont.load_default(18),
            anchor="mm",
        )
    for i, k in enumerate(KEYS):
        stats = json.loads((DEST / (k + ".json")).read_text())
        ref = read(HOME, k)
        base = read(OUT, k + "-anchored")
        images = [ref, base]
        result[k] = dict(
            confirmed=stats["confirmed_patterns"],
            selected=stats["selected"],
            gaps=stats["gaps"],
        )
        for name in METHODS:
            test = read(DEST, k + "-" + name)
            images.append(test)
            rows = []
            for v in range(8):
                row = measure(tile(ref, v), tile(base, v), tile(test, v))
                rows.append(row["anchored"])
            result[k][name] = rows
        for j, im in enumerate(images):
            pic = Image.fromarray(tile(im, 1))
            pic = pic.crop(pic.getchannel("A").getbbox())
            pic.thumbnail((194, 165), Image.Resampling.LANCZOS)
            board.paste(
                pic,
                (100 + 200 * j - pic.width // 2, 131 + 175 * i - pic.height // 2),
                pic,
            )
    board.save(DEST / "comparison.png")
    (ROOT / "docs/experimentos/patterns.json").write_text(
        json.dumps(result, indent=2) + "\n"
    )


if __name__ == "__main__":
    prepare()
    audit()
