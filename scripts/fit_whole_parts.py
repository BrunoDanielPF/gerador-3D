"""Reconstruct a component library and record mask agreement per view."""

from detect_whole_parts import run, prior, keys
from study_volumes_v2 import baseline, render
from app.whole_components import instances, reconstruct
from app.residual_volume import overlaps
from app.coherent_control import ANGLES
import numpy as np
import json
import sys
from itertools import chain
from app.part_fitting import round_parts, paint_piece


def load_masks(k):
    dest = run / k
    records = json.loads((dest / "boxes.json").read_text())
    with np.load(dest / "masks.npz") as z:
        masks = dict(z)
    with np.load(prior / k / "frames.npz") as z:
        return instances(records, masks, {r: z["ref_" + r] for r in ANGLES})


def fit(k):
    dest = run / k
    obj, parts, cams, path, labels = baseline(k)
    groups = load_masks(k)
    with np.load(prior / k / "frames.npz") as z:
        refs = {r: z["ref_" + r] for r in ANGLES}
    candidates = []
    for name, part, masks in chain(
        reconstruct(obj, cams, refs, groups), round_parts(obj, cams, refs, groups)
    ):
        if name == "wheel" and not ({"left", "right"} & set(masks)):
            continue
        if name == "ear" and part.extents[0] > part.extents[1] * 1.55:
            continue
        rendered = render(part, {r: cams[r] for r in masks}, 640)
        scores = {}
        for r, mask in masks.items():
            surface = rendered[r][:, :, 3] > 0.5
            scores[r] = float((mask & surface).sum() / (mask | surface).sum())
        if sum(v > 0.43 for v in scores.values()) >= 3:
            paint_piece(part, masks, refs, cams)
            candidates.append(
                (np.median(list(scores.values())), name, part, scores, masks)
            )
    result = []
    kept = []
    used = set()
    for score, name, part, scores, masks in sorted(candidates, key=lambda a: -a[0]):
        if any(overlaps(part, p) for p in kept):
            continue
        evidence = {id(masks[r]) for r, iou in scores.items() if iou > 0.43}
        if len(evidence - used) < 3 or np.mean(list(scores.values())) < 0.5:
            continue
        used.update(evidence)
        kept.append(part)
        file = "piece_" + str(len(result)) + ".glb"
        part.export(dest / file)
        result.append(dict(label=name, file=file, iou=scores))
    print(
        k,
        list(groups),
        [
            (rec["label"], round(float(np.mean(list(rec["iou"].values()))), 2))
            for rec in result
        ],
        flush=True,
    )
    (dest / "pieces.json").write_text(json.dumps(result, indent=2))


if __name__ == "__main__":
    for k in sys.argv[1:] or keys:
        fit(k)
