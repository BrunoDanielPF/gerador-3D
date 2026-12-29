"""Repaint controls from the existing motion trial. Compare identical poses."""

from pathlib import Path
import sys
import json
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_motion_repaint import (
    OUT as MOTION,
    KEYS,
    HOME,
    ROOT,
    godot,
)
from scripts.check_silhouette import read, tile, score
from private_studio.paint_package import update, image_and_buffer
from private_studio.detail_guard import variants

OUT = HOME.parent / "detail-guard"
METHODS = ["original", "repaint", "gaps", "detail"]


def prepare():
    items = []
    src = OUT / "source"
    src.mkdir(parents=True, exist_ok=True)
    counts = {}
    for k in KEYS:
        job = HOME / "jobs" / k
        counts[k] = {}
        for i, stem in enumerate(["model", "model-lod1", "model-lod2"]):
            name = stem + ".glb"
            clip = f"motion-{i}.glb"
            old = image_and_buffer(job / name)[0]
            new = image_and_buffer(MOTION / k / "after/car" / clip)[0]
            with Image.open(job / "diagnostics" / (stem + "-conflicts.png")) as im:
                options, counts[k][stem] = variants(
                    old, new, np.array(im.convert("RGB"))
                )
            options["repaint"] = Image.fromarray(new)
            for method in METHODS:
                stage = OUT / k / method
                stage.mkdir(parents=True, exist_ok=True)
                if method == "original":
                    (stage / name).write_bytes((job / name).read_bytes())
                else:
                    update(job, stage, name, old, options[method])
                    if method != "repaint":
                        update(job, stage, clip, old, options[method])
                tag = f"{k}-{i}-{method}"
                (src / (tag + ".glb")).write_bytes((stage / name).read_bytes())
                items.append(dict(id=tag, unlit=True))
        print(k, flush=True)
    (OUT / "counts.json").write_text(json.dumps(counts))
    (OUT / "sources.json").write_text(json.dumps(items))
    godot(OUT, "render_beta.gd", [], False)


def audit():
    rows = json.loads((OUT / "counts.json").read_text())
    for k, data in rows.items():
        ref = read(HOME, k)
        for i, (stem, stats) in enumerate(data.items()):
            images = [read(OUT, f"{k}-{i}-{m}") for m in METHODS]
            if any(
                not np.array_equal(images[0][:, :, 3], im[:, :, 3]) for im in images[1:]
            ):
                raise ValueError("Silhouette changed")
            values = []
            for v in range(8):
                a = tile(ref, v)
                b = tile(images[0], v)
                values.append([score([a, b, tile(im, v)])[1][1:] for im in images])
            stats["views"] = np.round(values, 6).tolist()
            print(k, i, np.array(values).mean(0).round(4).tolist(), flush=True)
    (ROOT / "docs/experimentos/detail-guard.json").write_text(
        json.dumps(rows, indent=2) + "\n"
    )


if __name__ == "__main__":
    prepare()
    audit()
