"""Check the visible footprint of a proposed fill before changing the atlas."""

import cv2
import numpy as np
from PIL import Image
from app.coherent_control import known_cameras
from app.regional_projection import grid
from app.texturing import SurfaceRenderer


def agreement(mesh, refs, base, candidate, size=512, repair_roles=None):
    before, after = [np.asarray(im)[::-1].astype("f") for im in (base, candidate)]
    h, w = before.shape[:2]
    pending = np.any(before != after, axis=2)
    ids = np.full((h, w), -1, np.int32)
    n = int(pending.sum())
    if not n:
        return base, base
    ids[pending] = np.arange(n)
    gain = np.zeros(n)
    energy = np.zeros(n)
    locked = np.zeros(n, bool)
    veto = np.zeros(n, bool)
    renderer = SurfaceRenderer(mesh, uv_pass=True)
    try:
        for role, (_, matrix) in known_cameras(mesh).items():
            coords = renderer.render(matrix, size, positions=True)
            mask = coords[:, :, 3] > 0.5
            center, span = grid(mask)
            ref = refs[role]
            src, width = grid(ref[:, :, 3] > 127)
            scale = span / width
            ref = cv2.warpAffine(
                ref,
                np.column_stack([np.eye(2) * scale, center - src * scale]),
                (size, size),
            )
            valid = (
                cv2.erode(
                    (mask & (ref[:, :, 3] > 245)).astype("uint8"),
                    np.ones((5, 5), "uint8"),
                    borderType=cv2.BORDER_CONSTANT,
                    borderValue=0,
                )
                > 0
            )
            xy = coords[:, :, :2] * np.array([w, h], "f") - 0.5
            observed, new = [
                cv2.remap(im, xy, None, cv2.INTER_LINEAR) for im in (before, after)
            ]
            step = new - observed
            touched = valid & np.any(step != 0, axis=2)
            if not touched.any():
                continue
            delta = step[touched]
            dot = ((ref[touched, :3] - observed[touched]) * delta).sum(1)
            sq = (delta**2).sum(1)
            kernel = np.ones((5, 5), "uint8")
            contrast = (cv2.dilate(ref, kernel) - cv2.erode(ref, kernel))[touched].max(
                1
            )
            points = xy[touched]
            corners = np.floor(points).astype(int)
            projected = np.zeros(n)
            power = np.zeros(n)
            for offset in ((0, 0), (0, 1), (1, 0), (1, 1)):
                p = corners + offset
                x, y = p.T
                index = ids[y.clip(0, h - 1), x.clip(0, w - 1)]
                weight = (1 - abs(points - p)).prod(1)
                use = (
                    (index >= 0)
                    & (weight > 0.02)
                    & (x >= 0)
                    & (x < w)
                    & (y >= 0)
                    & (y < h)
                )
                if repair_roles is not None and role not in repair_roles:
                    locked[index[use]] = True
                    continue
                veto[index[use & (contrast > 45) & (weight > 0.15)]] = True
                projected += np.bincount(
                    index[use], weights=(weight * dot)[use], minlength=n
                )
                power += np.bincount(
                    index[use], weights=(weight * sq)[use], minlength=n
                )
            veto |= (power > 4) & (projected < 0.5 * power)
            gain += projected
            energy += power
    finally:
        renderer.close()
    alpha = np.clip(gain / np.maximum(energy, 1), 0, 1)
    alpha[(energy <= 4) | veto] = 0

    def blend(fraction):
        out = before.copy()
        out[pending] += fraction[:, None] * (after[pending] - before[pending])
        return Image.fromarray(np.rint(out[::-1]).astype("uint8"))

    if repair_roles is not None:
        return blend(np.where((energy > 0) & ~locked, alpha, 1.0)), blend(
            np.where((energy > 0) & ~locked, 0.5 + 0.5 * alpha, 1.0)
        )
    return blend(alpha), blend(alpha * 0.25)


def orthographic(mesh, folder, variants):
    from .silhouette import align
    from app.regional_projection import assess

    views = align(mesh, folder, 512)
    return assess(
        mesh,
        {r: img for r, (_, img) in views.items()},
        {k: variants[k] for k in ("original", "anchored", "filtered")},
        {},
        {},
        cameras={r: (None, m) for r, (m, _) in views.items()},
    )


def accepted(scores):
    from .reserve import improved
    from .paint import select_repair

    return (
        improved(dict(scores, tracked=scores["filtered"]))
        and select_repair(scores) == "filtered"
    )


def recover(mesh, refs, variants, scores):
    """Try the disputed cameras separately, locking areas shared with good views."""
    from .reserve import improved
    from app.regional_projection import assess

    if "tracked" not in variants or improved(scores):
        return
    candidate, _ = agreement(mesh, refs, variants["anchored"], variants["tracked"])
    metrics = assess(mesh, refs, {"filtered": candidate}, {}, {})["filtered"]
    if not improved(dict(scores, tracked=metrics)):
        problems = np.any(
            metrics[:, :2] > np.minimum(scores["anchored"], scores["original"])[:, :2],
            axis=1,
        )
        if not problems.any() or problems.all():
            return
        roles = [
            role for role, bad in zip(known_cameras(mesh), problems, strict=True) if bad
        ]
        full, half = agreement(mesh, refs, variants["original"], candidate, 576, roles)
        choices = {"local": full, "half": half}
        measured = assess(mesh, refs, choices, {}, {})
        valid = [
            key for key in choices if improved(dict(scores, tracked=measured[key]))
        ]
        if not valid:
            return
        best = min(valid, key=lambda k: measured[k][:, 0].mean())
        candidate, metrics = choices[best], measured[best]
    variants["filtered"] = candidate
    scores["filtered"] = metrics
