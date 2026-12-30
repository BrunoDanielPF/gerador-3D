"""Investigate fallback after bounded regional corrections on legacy atlases."""

import numpy as np
from scipy.ndimage import distance_transform_edt
from .paint import FALLBACK


def candidates(tex, seen, missing, protected, surface):
    gap = missing & ~seen & ~protected
    delta = np.abs(tex.astype(np.int16) - FALLBACK).max(2)
    extra = gap & (delta > 0) & (delta <= 18)
    known = seen & surface
    if not known.any():
        return extra, np.zeros_like(extra)
    indices = distance_transform_edt(
        ~known, return_distances=False, return_indices=True
    )
    # If the nearest observed texel supports the hue, avoid touching the area.
    local = extra & (delta[tuple(indices)] > 36)
    return extra, local


def recorded(path, tex, seen, missing, protected):
    from PIL import Image

    with Image.open(path) as im:
        if im.mode != "L" or im.size != tex.shape[:2][::-1]:
            raise ValueError("Invalid paint origin format")
        flags = np.asarray(im)[::-1]
    if not np.isin(flags, [0, 128, 255]).all():
        raise ValueError("Unknown origin label")
    delta = np.abs(tex.astype(np.int16) - FALLBACK).max(2)
    return (flags == 128) & missing & ~seen & ~protected & (delta > 0) & (delta <= 18)


def improved(scores):
    """Require gains against the current fill and no loss against the original."""
    if "tracked" not in scores:
        return False
    proposed = np.asarray(scores["tracked"], float)
    for key in ("anchored", "original"):
        base = np.asarray(scores[key], float)
        if (
            proposed.shape != (8, 3)
            or base.shape != (8, 3)
            or not np.isfinite([base, proposed]).all()
        ):
            return False
        if (
            np.any(proposed[:, :2] > base[:, :2])
            or proposed[:, 0].mean() >= base[:, 0].mean()
        ):
            return False
    return True
