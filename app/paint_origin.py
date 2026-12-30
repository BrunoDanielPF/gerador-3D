"""Track unobserved fallback that survives the bounded regional projection."""

import numpy as np
from PIL import Image

FALLBACK = np.array([165, 107, 56])


def capture(sampler, colors, weights, occupied):
    observed = getattr(sampler, "last_observed", None)
    if observed is None or "conflicts" not in getattr(sampler, "last_diagnostics", {}):
        return None
    protected = getattr(sampler, "last_protected", np.zeros(len(colors), bool))
    eligible = (
        (~np.asarray(observed, bool)) & (~np.asarray(protected, bool)) & (weights == 0)
    )
    eligible &= np.max(np.abs(colors - [0.65, 0.42, 0.22]), axis=1) < 1e-6
    atlas = np.zeros_like(occupied, dtype=bool)
    atlas[occupied] = eligible
    return atlas[::-1]


def before_projection(mask, image):
    return mask & np.all(np.asarray(image) == FALLBACK, axis=2)


def record(folder, stem, mask, projected, final):
    # A pixel changed by any subsequent paint stage has lost its provenance.
    final = np.asarray(final)
    stable = np.all(final == projected, axis=2)
    delta = np.abs(final.astype(np.int16) - FALLBACK).max(2)
    active = mask & stable & (delta <= 18)
    flags = np.zeros(mask.shape, np.uint8)
    flags[active] = 255
    flags[active & (delta > 0)] = 128
    path = folder / "diagnostics" / (stem + "-paint-origin.png")
    path.parent.mkdir(exist_ok=True)
    Image.fromarray(flags).save(path)
    return dict(
        file=path.relative_to(folder).as_posix(),
        initial=int(mask.sum()),
        unchanged=int((flags == 255).sum()),
        shifted=int((flags == 128).sum()),
        excluded=int((mask & ~active).sum()),
    )
