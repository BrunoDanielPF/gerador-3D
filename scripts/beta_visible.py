"""Compare visibility-guided coverage to the previous fill in exported GLBs."""

import json
from pathlib import Path
import sys
import numpy as np
from PIL import Image, ImageFont, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_manifest import HOME, ROOT, MANIFEST, sha
from scripts.beta_run import ordered
from scripts.beta_wheel_review import godot
from scripts.check_silhouette import read, tile, score
from private_studio.paint_package import update
from private_studio.paint import proposals

OUT = HOME.parent / "visible"
METHODS = ("anchored", "visible", "guided")


def prepare(keys):
    src = OUT / "source"
    src.mkdir(exist_ok=True, parents=True)
    items = []
    for key in keys:
        job = HOME / "jobs" / key
        model = job / "model.glb"
        if sha(model) != json.loads((job / "result.json").read_text())[
            "model_sha256"
        ] or sha(model) != sha(HOME / "review/source" / (key + ".glb")):
            raise ValueError("Changed model")
        folder = OUT / key
        folder.mkdir(exist_ok=True)
        stats, variants = proposals(job, "model", visibility=True)
        (folder / "stats.json").write_text(json.dumps(stats))
        for method in METHODS:
            stage = folder / method
            stage.mkdir(exist_ok=True)
            update(
                job,
                stage,
                "model.glb",
                np.asarray(variants["original"]),
                variants[method],
            )
            tag = key + "-" + method
            (src / (tag + ".glb")).write_bytes((stage / "model.glb").read_bytes())
            items.append(dict(id=tag, unlit=True))
    (OUT / "sources.json").write_text(json.dumps(items))
    godot(OUT, "render_beta.gd", [], False)


def audit(keys):
    report = {}
    board = Image.new("RGB", (800, 42 + len(keys) * 178), "white")
    d = ImageDraw.Draw(board)
    d.rectangle((0, 0, 800, 42), fill="#152c42")
    for j, title in enumerate(["Entrada", "Original", "Anterior", "Guiada"]):
        d.text(
            (100 + j * 200, 21),
            title,
            font=ImageFont.load_default(19),
            fill="white",
            anchor="mm",
        )
    for i, key in enumerate(keys):
        ref, original = read(HOME, key), read(HOME / "review", key)
        stats = json.loads((OUT / key / "stats.json").read_text())
        record = dict(
            gaps=stats["gaps"], remaining=stats["remaining"], selected=stats["selected"]
        )
        angle = 1
        images = [ref, original]
        for method in METHODS:
            trial = read(OUT, key + "-" + method)
            if not np.array_equal(trial[:, :, 3], original[:, :, 3]):
                raise ValueError("Silhouette drift")
            scores = np.array(
                [
                    score([tile(frame, k) for frame in [ref, original, trial]])
                    for k in range(8)
                ]
            )
            record["original"] = scores[:, 0, 1:].round(6).tolist()
            record[method] = scores[:, 1, 1:].round(6).tolist()
            if method != "visible":
                images.append(trial)
        for j, image in enumerate(images):
            pic = Image.fromarray(tile(image, angle))
            pic = pic.crop(pic.getchannel("A").getbbox())
            pic.thumbnail((194, 168), Image.Resampling.LANCZOS)
            board.paste(
                pic,
                (j * 200 + 100 - pic.width // 2, 42 + i * 178 + 89 - pic.height // 2),
                pic,
            )
        d.line((0, 41 + (i + 1) * 178, 800, 41 + (i + 1) * 178), fill="#bfcbd3")
        report[key] = record
    board.save(OUT / "comparison.png")
    (ROOT / "docs/experimentos/visible.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    keys = [r["id"] for r in ordered(json.loads(MANIFEST.read_text())["cases"])[:10]]
    prepare(keys)
    audit(keys)
