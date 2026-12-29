"""Recover a single cool or neutral material contaminated by the brown prior."""

import numpy as np
from PIL import Image
from .paint import FALLBACK, ANGLES, unsupported_prior


def infer(refs):
    if not unsupported_prior(refs):
        return
    samples = []
    for role in ANGLES:
        frame = refs[role]
        pixels = frame[frame[:, :, 3] > 240, :3].astype("f")
        if len(pixels) < 200:
            return
        # Require consistent channel order even on thin details.
        if np.any(pixels[:, 0] - pixels[:, 2] > 8):
            return
        samples.append(pixels[:: max(1, len(pixels) // 5000)])
    values = np.concatenate(samples)
    # A range of shades is allowed. A second color direction is not.
    if np.linalg.eigvalsh(np.cov(values.T))[-2] > 4:
        return
    mid = np.median(values, axis=0)
    if mid.mean() < 60:
        return
    return mid


def estimate(folder):
    refs = {}
    for role in ANGLES:
        with Image.open(folder / "references" / (role + ".png")) as im:
            refs[role] = np.array(im.convert("RGBA"))
    return infer(refs)


def clean(image, mid, allowed):
    # The convex mixture must reproduce all three channels to within rounding
    # and a small interpolation tolerance. Leave unrelated colors intact.
    rgb = image.astype("f")
    vector = FALLBACK.astype("f") - mid
    t = np.einsum("ijk,k->ij", rgb - mid, vector) / np.dot(vector, vector)
    residual = rgb - mid - t[:, :, None] * vector
    mask = (
        (t > 0.06)
        & (t <= 1.035)
        & (np.abs(residual).max(2) < 10)
        & (rgb[:, :, 0] - rgb[:, :, 2] > 8)
    )
    if allowed.shape != mask.shape or allowed.dtype != bool:
        raise ValueError("Missing aligned permission mask")
    mask &= allowed
    out = image.copy()
    out[mask] = np.rint(mid).astype("uint8")
    return out, int(mask.sum())
