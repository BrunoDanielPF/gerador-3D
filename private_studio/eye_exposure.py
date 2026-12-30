"""Score one shared surface stroke per eye by projected exposure and muzzle spacing."""

import cv2
import numpy as np
from .eye_rays import project, tracks
from .eye_placement import stencil


def muzzle(frame, eyes, *, threshold=74):
    """Use a centered mouth or a matched nostril pair. Reject ambiguous evidence."""
    span = np.linalg.norm(eyes[1] - eyes[0])
    center = eyes.mean(0)
    valid = (frame[:, :, 3] > 220) & (
        cv2.cvtColor(frame, cv2.COLOR_RGBA2GRAY) < threshold
    )
    _, _, boxes, centers = cv2.connectedComponentsWithStats(valid.astype("uint8"))
    choices = []
    for box, c in zip(boxes[1:], centers[1:]):
        x, y = (c - center) / span
        w, h, n = box[2:]
        if (
            abs(x) < 0.26
            and 0.04 < y < 0.78
            and 0.05 * span <= h <= 0.2 * span
            and n >= 0.004 * span**2
        ):
            if abs(x) < 0.07 and 0.18 * span < w < 0.47 * span:
                choices.append((c, "center"))
            elif -0.24 < x < -0.09 and 0.08 * span < w < 0.23 * span:
                for other, d in zip(boxes[1:], centers[1:]):
                    if (
                        abs(d[1] - c[1]) < span * 0.055
                        and abs((d[0] + c[0]) / 2 - center[0]) < 0.055 * span
                        and 0.65 * n < other[4] < 1.45 * n
                    ):
                        choices.append(((c + d) * 0.5, "pair"))
    return choices[0] if len(choices) == 1 else None


def exposure(points, matrix, depth):
    xy = project(points, matrix)
    pixels = np.rint(xy).astype(int)
    valid = np.all((pixels >= 0) & (pixels < 512), axis=-1)
    x, y = np.clip(pixels, 0, 511).reshape(-1, 2).T
    hits = depth[y, x].reshape((*valid.shape, 4))
    visible = (
        valid
        & (hits[..., 3] > 0.5)
        & (abs((points - hits[..., :3]) @ matrix[2, :3]) * 256 < 2)
    )
    return xy, visible


def candidates(
    index, track, feature, ref, matrices, depths, scale, shift, span, guarded
):
    diagonal = ("front_right", "front_left")[index]
    profile = ("right", "left")[index]
    center = track[diagonal][0]
    # Sample real ink on the oblique surface at every candidate center.
    sy, sx = np.nonzero(stencil(ref, feature)[:, :, 0] > 0.5)
    offsets = np.rint(
        (np.column_stack((sx, sy)) - feature["center"]) * [scale * 1.15, scale]
    ).astype(int)
    offsets = np.unique(offsets, axis=0)
    y, x = np.mgrid[-32:33, -36:37]
    anchors = np.stack((x.ravel(), y.ravel()), 1) + np.rint(center).astype(int)
    uv = anchors[:, None, :] + offsets
    ok = np.all((uv >= 0) & (uv < 512), axis=(1, 2))
    anchors, uv = anchors[ok], uv[ok]
    frame = depths[diagonal]
    samples = frame[uv[:, :, 1], uv[:, :, 0]]
    hits = frame[anchors[:, 1], anchors[:, 0]]
    points = hits[:, :3]
    size = feature["box"][2] * scale
    radius = (
        np.linalg.norm(samples[:, :, :3] - points[:, None, :], axis=2)
        * np.linalg.norm(matrices[diagonal][0, :3])
        * 256
    )
    valid = (
        (hits[:, 3] > 0.5)
        & (samples[:, :, 3] > 0.5).all(1)
        & (radius.max(1) < 1.45 * size)
    )
    points = points[valid]
    samples = samples[valid, :, :3]
    cost = np.zeros(len(points))
    viable = np.ones(len(points), bool)
    evidence = {}
    for role, matrix in matrices.items():
        xy, visible = exposure(samples, matrix, depths[role])
        fraction = visible.mean(1)
        extent = np.max(np.where(visible, xy[:, :, 0], -1e3), 1) - np.min(
            np.where(visible, xy[:, :, 0], 1e3), 1
        )
        width = np.maximum(extent + 1, 0) / size
        coverage = np.minimum(width, fraction)
        evidence[role] = coverage
        if role not in track:
            cost += (6 if guarded and role.startswith("back") else 1.3) * coverage**2
            continue
        target = track[role][0].copy()
        target += shift * (1 if role == "front" else 0.45 if role == diagonal else 0.15)
        error = (project(points, matrix) - target) / span
        weight = (6 if guarded else 2.5) if role == "front" else 1.0
        cost += weight * (
            9 * np.sum(error**2, 1) + 1.6 * np.maximum(0.85 - coverage, 0) ** 2
        )
        if role in ("front", profile, diagonal):
            viable &= coverage > 0.32
    keep = np.flatnonzero(viable)
    if not len(keep):
        return None
    ids = keep[np.argsort(cost[keep])[:120]]
    return points[ids], cost[ids], {k: v[ids] for k, v in evidence.items()}


def choose(
    group, refs, aligned, front, matrices, depths, transforms, local=True, guarded=False
):
    pair = tracks(group, transforms)
    eyes = np.array([t["front"][0] for t in pair])
    span = np.linalg.norm(eyes[1] - eyes[0])
    a, b = muzzle(aligned, eyes), muzzle(front, eyes)
    shift = np.zeros(2)
    if local:
        if not a or not b or a[1] != b[1] or np.linalg.norm(b[0] - a[0]) > 0.62 * span:
            return None
        shift = b[0] - a[0]
    options = [
        candidates(
            i,
            track,
            group["front"][i],
            refs["front"],
            matrices,
            depths,
            transforms["front"][0],
            shift,
            span,
            guarded,
        )
        for i, track in enumerate(pair)
    ]
    if any(o is None for o in options):
        return None
    left, right = [project(p, matrices["front"]) for p, _, _ in options]
    delta = (right[None, :, :] - left[:, None, :]) / span
    cost = (
        options[0][1][:, None]
        + options[1][1][None, :]
        + 8 * (delta[:, :, 0] - 1) ** 2
        + 20 * delta[:, :, 1] ** 2
    )
    cost[
        (delta[:, :, 0] < 0.7) | (delta[:, :, 0] > 1.6) | (abs(delta[:, :, 1]) > 0.14)
    ] = np.inf
    if not np.isfinite(cost).any():
        return None
    choice = np.unravel_index(cost.argmin(), cost.shape)
    return dict(
        anchors=[o[0][i].tolist() for o, i in zip(options, choice)],
        exposure=[
            {k: float(v[i]) for k, v in o[2].items()} for o, i in zip(options, choice)
        ],
        shift=shift.tolist(),
    )


def strokes(clean, frame):
    original = cv2.cvtColor(clean, cv2.COLOR_RGBA2GRAY).astype("f")
    candidate = cv2.cvtColor(frame, cv2.COLOR_RGBA2GRAY).astype("f")
    visible = (original - candidate > 45) & (candidate < 125) & (frame[:, :, 3] > 180)
    _, _, boxes, centers = cv2.connectedComponentsWithStats(visible.astype("uint8"))
    return sorted(
        [
            dict(area=int(n), center=p.tolist())
            for (_, _, w, h, n), p in zip(boxes[1:], centers[1:])
            if n >= 6 and w >= 3 and h >= 2
        ],
        key=lambda m: m["center"][0],
    )


def center_error(expected, seen):
    if len(expected) != len(seen) or not seen:
        return None
    target = np.asarray(expected, float)
    actual = np.array([s["center"] for s in seen])
    delta = target[np.argsort(target[:, 0])] - actual[np.argsort(actual[:, 0])]
    return float(np.linalg.norm(delta, axis=1).mean())


def confirmed(rows, group, blank, revised):
    if len(rows) != 5 or len(blank) != 5 or len(revised) != 5:
        return False
    for (role, _, original, boxes), clear, frame in zip(rows, blank, revised):
        after = strokes(clear, frame)
        if len(after) != len(group[role]):
            return False
        if role == "front":
            if len(strokes(clear, original)) != 4 or len(after) != 2:
                return False
            centers = boxes[:, :2] + boxes[:, 2:] / 2
            centers = centers[np.argsort(centers[:, 0])]
            span = np.linalg.norm(centers[1] - centers[0])
            distances = np.linalg.norm(
                np.array([a["center"] for a in after]) - centers, axis=1
            )
            if np.any(distances > span * 0.45):
                return False
    return {r[0] for r in rows} == {
        "front",
        "left",
        "right",
        "front_left",
        "front_right",
    }


def alternative(mesh, folder, group, fixed, rows, clean):
    from .drawn_eyes import references, render
    from .eye_rays import depths_for
    from .eye_placement import place
    from .paint_package import update
    from pathlib import Path
    from tempfile import TemporaryDirectory

    cameras, t = fixed
    matrices = {r: c[0] for r, c in cameras.items()}
    if len(matrices) != 8 or rows[0][0] != "front":
        return None
    refs = references(folder)
    depths = depths_for(mesh, matrices)
    choice = choose(
        group, refs, rows[0][1], rows[0][2], matrices, depths, t, guarded=True
    )
    if not choice:
        return None
    tex = place(
        mesh,
        clean,
        refs,
        group["front"],
        matrices,
        depths,
        t,
        {"guarded": choice["anchors"]},
    )["guarded"]
    blank, revised = (
        [r[2] for r in render(mesh, folder, group, fixed=fixed, texture=texture)]
        for texture in (clean, tex)
    )
    if not confirmed(rows, group, blank, revised):
        return None
    errors = {}
    for (role, _, _, _), clear, frame in zip(rows, blank, revised, strict=True):
        scale, offset = t[role]
        targets = [np.asarray(item["center"]) * scale + offset for item in group[role]]
        errors[role] = center_error(targets, strokes(clear, frame))
    old = np.array(mesh.visual.material.baseColorTexture.convert("RGB"))
    with TemporaryDirectory(dir=folder.parent) as tmp:
        stage = Path(tmp)
        update(folder, stage, "model.glb", old, tex)
        (stage / "model.glb").replace(folder / "eye-alternative.glb")
        from .surface_consensus import forehead_preview
        import logging

        try:
            preview = forehead_preview(
                mesh, folder, group, fixed, choice, refs, clean, tex, revised, stage
            )
        except Exception:
            logging.exception("Forehead preview unavailable")
            preview = None
    return revised, errors, preview
