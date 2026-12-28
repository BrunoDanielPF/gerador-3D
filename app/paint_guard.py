"""Veto shape changes that degrade the selected paint in any reference view."""

import numpy as np
from .part_geometry import fit
from .regional_projection import assess, semantic_regions, known_cameras


def compare(before, after, faces_before, faces_after):
    a, b, x, y = [
        np.asarray(v, dtype=float) for v in (before, after, faces_before, faces_after)
    ]
    if (
        a.shape != (8, 3)
        or b.shape != a.shape
        or x.shape != y.shape
        or (x.size and (x.ndim != 2 or x.shape[1] != 2))
        or not all(np.isfinite(v).all() for v in (a, b, x, y))
    ):
        return dict(accepted=False, reason="incomplete")
    delta = b - a
    # The third metric is contrast relative to the reference, with 1 ideal.
    delta[:, 2] = abs(b[:, 2] - 1) - abs(a[:, 2] - 1)
    failed = np.any(delta > [0.05, 0.006, 0.01], axis=1)
    facial = bool(x.size and np.any(y - x > [0.25, 0.35]))
    accepted = not (
        failed.any() or facial or (delta.mean(0) > [0.01, 0.001, 0.002]).any()
    )
    return dict(
        accepted=accepted,
        mean_delta=delta.mean(0).tolist(),
        failed_views=np.flatnonzero(failed).tolist(),
        facial_veto=facial,
        face_regions=len(x),
    )


def guarded_fit(mesh, plan, inputs):
    if not inputs:
        return fit(mesh, plan)
    old = mesh.vertices.copy()
    report = fit(mesh, plan)
    if not report["applied"]:
        return report
    proposed = mesh.vertices.copy()
    mesh.vertices = old
    refs, obs = inputs
    try:
        if obs.get("adaptive_paint"):
            obs = semantic_regions(obs)

        def measure():
            face = {}
            data = assess(
                mesh,
                refs,
                {"selected": mesh.visual.material.baseColorTexture},
                obs,
                face,
            )
            return data["selected"], face["selected"]

        a, x = measure()
        mesh.vertices = proposed
        b, y = measure()
        check = compare(a, b, x, y)
        check["roles"] = list(known_cameras(mesh))
    except ValueError:
        check = dict(accepted=False, reason="insufficient_evidence")
    report["paint_guard"] = check
    if not check["accepted"]:
        mesh.vertices = old
        report.update(applied=False, reason="paint_guard")
    return report
