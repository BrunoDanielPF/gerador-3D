"""Evaluate eye shape counts and positions separately on reloaded GLBs."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_eye_placement import (
    CASES,
    ROOT,
    OUT,
    BASE,
    load_paint_mesh,
    align,
    detect,
    references,
    render,
)
from private_studio.eye_matches import match


def run():
    result = {}
    for k, name in CASES.items():
        folder = ROOT / "data/models" / name
        group = detect(references(folder))
        if not group:
            continue
        transforms = {}
        cams = align(
            load_paint_mesh(folder / "model.glb"), folder, 512, transforms=transforms
        )
        result[k] = {}
        paths = dict(
            original=folder,
            parallel=BASE / k / "parallel",
            single=OUT / k / "single",
            recalibrated=OUT / k / "recalibrated",
            robust=OUT / k / "robust",
        )
        if (OUT / k / "combined/model.glb").exists():
            paths["combined"] = OUT / k / "combined"
        for mode, src in paths.items():
            mesh = load_paint_mesh(src / "model.glb")
            rows = list(render(mesh, folder, group, fixed=(cams, transforms)))
            for key, col in [("reference", 1), (mode, 2)]:
                result[k][key] = {
                    r: match(ref, row[col], boxes)
                    for row in rows
                    for r, ref, _, boxes in [row]
                }
        for mode, values in result[k].items():
            print(
                k,
                mode,
                [s["detected"] for s in values.values()],
                sum(s["missing"] for s in values.values()),
                sum(s["extra"] for s in values.values()),
            )
    (ROOT / "docs/experimentos/eye-matches.json").write_text(
        json.dumps(result, indent=2) + "\n"
    )


if __name__ == "__main__":
    run()
