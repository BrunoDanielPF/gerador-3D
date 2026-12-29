"""Withhold proposed paint near surfaces seen from a deteriorating view."""

import cv2
import numpy as np
from PIL import Image
from app.regional_projection import assess, known_cameras, SurfaceRenderer
from .paint import select_repair


def risks(scores):
    def parse(key):
        a = np.array(scores[key], dtype=float, copy=True)
        if a.shape != (8, 3) or not np.isfinite(a).all():
            raise ValueError("Incomplete scores")
        a[:, 2] = abs(a[:, 2] - 1)
        return a

    return (parse("anchored") - parse("original") > [0, 0.001, 0.002]).any(1)


def footprint(uv, size):
    mask = np.zeros((size, size), np.uint8)
    pix = np.floor(uv * size - 0.5).astype(int)
    for i in (0, 1):
        for j in (0, 1):
            mask[
                (pix[:, 1] + i).clip(0, size - 1), (pix[:, 0] + j).clip(0, size - 1)
            ] = 1
    return mask[::-1].copy()


def candidates(mesh, refs, old, new, scores):
    risk = risks(scores)
    if not risk.any() or risk.all():
        return None
    w, h = old.size
    if w != h or old.size != new.size:
        raise ValueError("Expected matching square atlases")
    mask = np.zeros((w, w), np.uint8)
    renderer = SurfaceRenderer(mesh, uv_pass=True)
    try:
        for bad, (_, matrix) in zip(risk, known_cameras(mesh).values(), strict=True):
            if not bad:
                continue
            coords = renderer.render(matrix, 576, positions=True)
            uv = coords[coords[:, :, 3] > 0.5, :2]
            if not len(uv) or not np.isfinite(uv).all():
                raise ValueError("Invalid projection")
            mask |= footprint(uv, w)
    finally:
        renderer.close()
    old, new = np.asarray(old), np.asarray(new)
    changed = (old != new).any(2)
    if not changed.any():
        return None
    choices = {"original": Image.fromarray(old)}
    coverage = {}
    for margin in [2, 6, 14]:
        keep = cv2.dilate(mask, np.ones((2 * margin + 1,) * 2, np.uint8)) == 0
        ratio = (changed & keep).sum() / changed.sum()
        if ratio < 0.05:
            continue
        tag = f"margin{margin}"
        coverage[tag] = float(ratio)
        choices[tag] = Image.fromarray(np.where(keep[:, :, None], new, old))
    if not coverage:
        return None
    measured = assess(mesh, refs, choices, {}, {})
    if not np.allclose(measured["original"], scores["original"], atol=1e-4):
        raise ValueError("Stale measurements")
    winner = select_repair(measured)
    report = dict(
        veto=risk.tolist(),
        coverage=coverage,
        winner=winner,
        scores={k: v.tolist() for k, v in measured.items()},
    )
    return report, choices[winner]


def level(folder, stem, previous):
    """Build an optional partial fill only from an existing verified anchored copy."""
    from .paint import ANGLES, load_paint_mesh

    if previous.get("exported") != "anchored":
        return None, None
    mesh = load_paint_mesh(folder / (stem + ".glb"))
    original = mesh.visual.material.baseColorTexture.convert("RGB")
    filled = load_paint_mesh(
        folder / "paint" / (stem + ".glb")
    ).visual.material.baseColorTexture.convert("RGB")
    if previous.get("approved"):
        return dict(previous), dict(original=original, anchored=filled)
    refs = {}
    for role in ANGLES:
        with Image.open(folder / "references" / (role + ".png")) as im:
            refs[role] = np.asarray(im.convert("RGBA").resize((512, 512)))
    result = candidates(mesh, refs, original, filled, previous["scores"])
    if not result:
        return None, None
    row, texture = result
    key = row["winner"]
    if key == "original" or row["coverage"][key] < 0.5:
        return None, None
    return dict(
        selected=key,
        scores=row["scores"],
        withheld_views=[
            role
            for role, bad in zip(known_cameras(mesh), row["veto"], strict=True)
            if bad
        ],
        retained_fraction=row["coverage"][key],
    ), {"original": original, key: texture}
