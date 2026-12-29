"""Study scale ambiguity in independently cropped orthographic views."""

import numpy as np
from scipy.optimize import least_squares
from .chassis_fit import project


def axes(points, ratios):
    points = np.asarray(points, dtype=float)
    ratios = np.asarray(ratios, dtype=float)
    if (
        points.ndim != 2
        or points.shape[1] != 3
        or len(points) < 4
        or not np.isfinite(points).all()
        or (np.ptp(points, 0) <= 1e-7).any()
        or ratios.shape != (8,)
        or not np.isfinite(ratios).all()
        or (ratios <= 0).any()
    ):
        raise ValueError("Invalid dimensions or views")

    def error(x):
        return np.log(project(points * np.exp([x[0], x[1], 0])) / ratios)

    fit = least_squares(
        error, [0.0, 0.0], bounds=(-0.4, 0.4), loss="soft_l1", f_scale=0.04, max_nfev=50
    )
    if not fit.success:
        raise ValueError("Aspect fit failed")
    scale = np.exp([*fit.x, 0])
    scale *= np.ptp(points, 0).max() / np.ptp(points * scale, 0).max()
    return scale
