"""Exercise studio parallel packages against existing wheel animation controls."""

import sys
import json
import shutil
import tempfile
from pathlib import Path
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_wheel_review import stage, frames, report, HOME, ROOT
from scripts.beta_motion_repaint import KEYS
from private_studio.paint_package import build_variant, image_and_buffer

OUT = HOME.parent / "parallel-motion"


def compare(folder, variant, base):
    for i, name in enumerate(["model.glb", "model-lod1.glb", "model-lod2.glb"]):
        if not np.array_equal(
            image_and_buffer(variant / name)[0],
            image_and_buffer(variant / f"motion-{i}.glb")[0],
        ):
            raise ValueError("Texture changed between static and animated exports")
    stage(base, {"before": folder, "after": variant})
    for i in range(3):
        original = base / "before/car" / f"poses-{i}.json"
        revised = base / "after/car" / f"poses-{i}.json"
        if (
            len(json.loads(original.read_text())) != 33
            or original.read_bytes() != revised.read_bytes()
        ):
            raise ValueError("Changed animation poses")
    rows = frames(base, ["before", "after"])
    for a, b in rows:
        for before, after in zip(a, b, strict=True):
            if not np.array_equal(
                np.asarray(before)[:, :, 3], np.asarray(after)[:, :, 3]
            ):
                raise ValueError("Silhouette changed")
    report(base, rows)
    with Image.open(base / "comparison.gif") as gif:
        return dict(
            frames=len(rows), gif_frames=gif.n_frames, views=len(rows[0][0]), poses=99
        )


def run():
    results = {}
    for key in KEYS:
        dest = OUT / key
        dest.mkdir(exist_ok=True, parents=True)
        with tempfile.TemporaryDirectory(dir=dest) as tmp:
            base = Path(tmp)
            folder = base / "studio"
            shutil.copytree(HOME / "jobs" / key, folder)
            levels = []
            variant = folder / "parallel"
            rejection = {}
            ok = build_variant(
                folder, levels.append, parallel=True, rejection=rejection
            )
            row = results[key] = dict(available=ok, checked=levels)
            if not ok:
                if not rejection:
                    raise ValueError(f"Unexpected comparison failure for {key}")
                row["rejection"] = rejection
            print(key, row, flush=True)
            if ok:
                row.update(compare(folder, variant, base))
                shutil.copyfile(base / "comparison.gif", dest / "comparison.gif")
        (OUT / "progress.json").write_text(json.dumps(results, indent=2))
    (ROOT / "docs/experimentos/parallel-motion.json").write_text(
        json.dumps(results, indent=2) + "\n"
    )


if __name__ == "__main__":
    run()
