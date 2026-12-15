"""Measure whether choosing between two seeds by cardinal IoU transfers to obliques."""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.asset_attributes import load_paint_mesh
from app.coherent_control import CARDINALS
from app.texturing import SurfaceRenderer
from scripts.benchmark_stage_quality import CASES, RESERVED, ROLES, board, rgba_image
from scripts.experiment_projective_bands import sha, save

DATA = ROOT / "data/experiments"
FOLDERS = {"12345": DATA / "trellis-native-evaluated-v1",
           "42": DATA / "trellis-seed42-evaluated-v1"}


def read(path):
    return json.loads(path.read_text())


def score(metrics, roles, key):
    if any(not metrics[r]["valid"] for r in roles):
        raise ValueError("Incomplete coverage")
    return float(np.mean([metrics[r][key] for r in roles]))


def main():
    results = {}
    images = {k: {} for k in FOLDERS}
    references = {}
    for folder in FOLDERS.values():
        manifest = read(folder / "manifest.json")
        if manifest["status"] != "completed" or not manifest["source_unchanged"]:
            raise ValueError("Incomplete evaluation")
        for path, digest in manifest["code_sha256"].items():
            if sha(ROOT / path) != digest:
                raise ValueError("Method drift")
    for case, ident in CASES.items():
        stage = DATA / "stage-quality-v4" / case / "report.json"
        matrices = read(stage)["fixed_matrices"]
        metrics = {}
        scores = {}
        for seed, folder in FOLDERS.items():
            report = read(folder / case / "report.json")
            run = report["native_run"]
            if run["argv"][run["argv"].index("--seed")+1] != seed:
                raise ValueError("Wrong seed")
            path = Path(run["argv"][2])
            if sha(path) != run["output_sha256"]["model.glb"]:
                raise ValueError("Model drift")
            mesh = load_paint_mesh(path)
            mesh.apply_transform(np.array(report["native_to_aligned"]))
            renderer = SurfaceRenderer(mesh)
            try:
                for role in ("front_left", "back_right"):
                    label = case + " / " + role
                    ref = ROOT / "data/models" / ident / "references" / (role+".png")
                    references[label] = Image.open(ref).convert("RGBA")
                    images[seed][label] = rgba_image(renderer.render(np.array(matrices[role]), 512))
            finally:
                renderer.close()
            metrics[seed] = report["geometry"]["candidate_clay"]
            metrics["control"] = report["geometry"]["baseline_clay"]
            scores[seed] = dict(triangles=run["triangles"], seconds=run["seconds"],
                                model_sha256=sha(path), topology=report["topology"],
                                gate=report["decision"]["geometry_gate"])
        selected = max(FOLDERS, key=lambda s: score(metrics[s], CARDINALS, "iou"))
        for key, views in metrics.items():
            scores.setdefault(key, {}).update(cardinal_iou=score(views, CARDINALS, "iou"),
                reserved_contour=score(views, RESERVED, "contour_pixels"),
                views={r: {k: views[r][k] for k in ("iou","contour_pixels")} for r in ROLES})
        results[case] = dict(selected=selected, scores=scores)
        print(case, selected, {s:round(v["reserved_contour"],3) for s,v in scores.items()}, flush=True)
    dest = ROOT / "docs/images/native-appearance"
    board(dest / "seeds.jpg", [("reference", "Referência"), ("12345", "Semente 12345"),
          ("42", "Semente 42")], tuple(references), images, references)
    save(dest / "seeds.json", dict(results=results, adopted=False,
         selection="Maximum cardinal mean IoU, original wins ties", code=sha(Path(__file__)),
         image_sha256=sha(dest / "seeds.jpg")))


if __name__ == "__main__":
    main()
