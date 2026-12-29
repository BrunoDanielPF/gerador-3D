"""Select using input crops alone. Evaluate the choice separately against held source renders."""

import sys
import json
from pathlib import Path
import numpy as np
from PIL import Image
import cv2

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_boundary_fit import HOME, ROOT, OUT, PRIOR, KEYS, read, views, measure
from app.reference_sheet import REFERENCE_ROLES
from app.regional_projection import grid


def align(image, mask):
    center, span = grid(mask)
    origin, width = grid(image[:, :, 3] > 127)
    scale = span / width
    return cv2.warpAffine(
        image,
        np.column_stack((np.eye(2) * scale, center - origin * scale)),
        (mask.shape[1], mask.shape[0]),
    )


def choose(control, current, candidate):
    values = np.array([control, current, candidate], float)
    if values.shape != (3, 8, 5) or not np.isfinite(values).all():
        raise ValueError("Need three complete 8-view series")
    base, old, new = values[:, :, :2]
    if np.any(new > np.maximum(base, old)):
        return False
    if np.any((new > base) & (old <= base)):
        return False
    return bool(
        ((new - old).mean(0) < 0).all()
        and (new[:, 1] > base[:, 1]).sum() < (old[:, 1] > base[:, 1]).sum()
    )


def run():
    output = {}
    for k in KEYS:
        initial = views(read(PRIOR, k + "-original"))
        before = views(read(PRIOR, k + "-spread"))
        after = views(read(OUT, k))
        control, current, candidate = [], [], []
        for role, a, b, c in zip(REFERENCE_ROLES, initial, before, after, strict=True):
            with Image.open(HOME / "jobs" / k / "references" / (role + ".png")) as img:
                ref = align(np.asarray(img.convert("RGBA")), a[:, :, 3] > 127)
            base = measure(ref, a, b)
            change = measure(ref, b, c)
            control.append(base["original"])
            current.append(base["anchored"])
            candidate.append(change["anchored"])
        decision = choose(control, current, candidate)
        output[k] = dict(
            selected=decision, control=control, current=current, candidate=candidate
        )
        print(k, decision, np.mean(np.subtract(candidate, current), 0)[:2], flush=True)
    (ROOT / "docs/experimentos/boundary-choice.json").write_text(
        json.dumps(output, indent=2) + "\n"
    )


if __name__ == "__main__":
    run()
