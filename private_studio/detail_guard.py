"""Preserve small printed strokes when repainting a texture in the same UV layout."""

import cv2
import numpy as np
from PIL import Image
from app.local_paint import recorded_paint_masks
from .paint import FALLBACK, select_repair


def detail_mask(rgb, observed):
    """Locate alternating strokes at two scales on known source texels."""
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.int16)
    seeds = np.zeros(gray.shape, bool)
    for axis in (0, 1):
        g = gray.swapaxes(0, axis)
        valid = observed.swapaxes(0, axis)
        for d in (1, 2, 4):
            center = g[d:-d]
            contrast = (center - g[: -2 * d]).astype("i") * (center - g[2 * d :])
            ok = valid[d:-d] & valid[: -2 * d] & valid[2 * d :]
            seeds.swapaxes(0, axis)[d:-d] |= ok & (contrast > 55**2)
    repeated = cv2.boxFilter(seeds.astype("f"), -1, (13, 13), normalize=False) >= 12
    return (
        cv2.dilate(
            repeated.astype("uint8"),
            cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (17, 17)),
        )
        > 0
    )


def variants(old, new, diagnostic):
    if (
        old.shape != new.shape
        or old.shape != diagnostic.shape
        or old.dtype != np.uint8
        or new.dtype != np.uint8
    ):
        raise ValueError("Mismatched atlas")
    seen, missing, protected = recorded_paint_masks(diagnostic)
    prior = (old == FALLBACK).all(2)
    gap = missing & ~protected & prior
    stroke = detail_mask(old, seen & ~protected & ~prior)
    keep = protected | (stroke & ~gap)
    return dict(
        gaps=Image.fromarray(np.where(gap[:, :, None], new, old)),
        detail=Image.fromarray(np.where(keep[:, :, None], old, new)),
    ), dict(
        protected=int(protected.sum()),
        strokes=int((stroke & seen).sum()),
        gaps=int(gap.sum()),
    )


def eligible(meta):
    motion = meta.get("motion", {})
    levels = motion.get("levels", [])
    return bool(
        motion.get("accepted")
        and len(levels) == 3
        and all(x.get("proposal", {}).get("kind") == "wheels" for x in levels)
    )


def trial(scores):
    a, b = (np.asarray(scores[k], float) for k in ("original", "detail"))
    if a.shape != (8, 3) or b.shape != a.shape or not np.isfinite([a, b]).all():
        return False
    delta = b - a
    return bool((delta[:, :2] <= 0).all() and delta[:, 0].mean() < -1)


class DetailTrial:
    def __init__(self):
        self.transfer = None

    def level(self, folder, stem):
        from app.asset_attributes import load_paint_mesh
        from app.regional_projection import assess
        from .silhouette import bake, align
        from .support_lod import PaintTransfer

        mesh = load_paint_mesh(folder / (stem + ".glb"))
        old = np.array(mesh.visual.material.baseColorTexture.convert("RGB"))
        if stem == "model":
            painted, _ = bake(mesh, folder)
            self.transfer = PaintTransfer(painted)
        else:
            painted = mesh.copy()
            self.transfer.apply(painted)
        with Image.open(folder / "diagnostics" / (stem + "-conflicts.png")) as im:
            versions, stats = variants(
                old,
                np.asarray(painted.visual.material.baseColorTexture.convert("RGB")),
                np.array(im.convert("RGB")),
            )
        candidates = dict(original=Image.fromarray(old), detail=versions["detail"])
        views = align(mesh, folder, 512)
        refs = {}
        for role in views:
            with Image.open(folder / "references" / (role + ".png")) as im:
                refs[role] = np.array(im.convert("RGBA").resize((512, 512)))
        scores = assess(mesh, refs, candidates, {}, {})
        ortho = assess(
            mesh,
            {r: img for r, (_, img) in views.items()},
            candidates,
            {},
            {},
            cameras={r: (None, m) for r, (m, _) in views.items()},
        )
        stats.update(
            scores={k: v.tolist() for k, v in scores.items()},
            orthographic={k: v.tolist() for k, v in ortho.items()},
            selected=select_repair(scores),
        )
        return stats, candidates
