"""Count conflicting provenance on archived atlases without exporting assets."""

import sys
import json
from pathlib import Path
from PIL import Image
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from private_studio.paint import FALLBACK
from app.local_paint import recorded_paint_masks


ROOT = Path(__file__).resolve().parents[1]


def run():
    result = {}
    for kind in ["head", "wheel-paint"]:
        report = result[kind] = dict(
            atlases=0, with_overlap=0, overlap=0, observed=0, missing=0
        )
        for path in sorted(
            (ROOT / "data/models").glob("*/diagnostics/model-" + kind + "-sources.png")
        ):
            folder = path.parents[1]
            atlas = folder / "model-texture.png"
            diag = path.parent / "model-conflicts.png"
            if not atlas.is_file() or not diag.is_file():
                continue
            with Image.open(atlas) as im:
                tex = np.asarray(im.convert("RGB"))
            with Image.open(diag) as im:
                conflict = np.asarray(im.convert("RGB"))
                seen, missing, protected = recorded_paint_masks(conflict)
            with Image.open(path) as im:
                source = np.asarray(im.convert("RGB"))
            additional = (
                recorded_paint_masks(
                    conflict,
                    **{"head_sources" if kind == "head" else "wheel_sources": source},
                )[2]
                & ~protected
            )
            risk = missing & additional & np.all(tex == FALLBACK, axis=2)
            report["atlases"] += 1
            report["with_overlap"] += int(risk.any())
            report["overlap"] += int(risk.sum())
            report["observed"] += int((seen & additional).sum())
            report["missing"] += int((missing & additional).sum())
        print(kind, report, flush=True)
    (ROOT / "docs/experimentos/source-masks.json").write_text(
        json.dumps(result, indent=2) + "\n"
    )


if __name__ == "__main__":
    run()
