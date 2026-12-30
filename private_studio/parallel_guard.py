"""Review parallel paint on fixed UVs and veto degradation of small features."""

import cv2
import numpy as np
from PIL import Image
from app.asset_attributes import load_paint_mesh
from app.regional_projection import assess, strength
from app.texturing import SurfaceRenderer
from .diagonal_fill import parallel_cameras, project
from .mark_owner import marks, tiny_pairs
from .detail_guard import trial
from .drawn_eyes import detect, references
from .eye_matches import check
from .silhouette import align


def footprint(ref, paint, valid):
    y, x = np.indices(valid.shape)
    h, w = valid.shape
    radius = np.hypot((y - h / 2) / h, (x - w / 2) / w)
    ring = (radius > 0.39) & valid
    core = (radius < 0.15) & valid
    if core.sum() < 5 or ring.sum() < 10:
        return None
    bg = np.median(ref[ring].astype(float), 0)
    direction = bg - np.median(ref[core].astype(float), 0)
    power = direction @ direction
    if power < 70**2:
        return None

    def mark(rgb):
        return (((bg - rgb) @ direction) > 0.5 * power) & valid

    a, b = mark(ref), mark(paint)
    if not a.any():
        return None
    return float((a & b).sum() / (a | b).sum())


def check_marks(ref, coords, textures):
    areas = marks(ref) + [spot for pair in tiny_pairs(ref) for spot in pair]
    if not areas:
        return []
    valid = (coords[:, :, 3] > 0.5) & (ref[:, :, 3] > 240)
    target = ref[:, :, :3].astype("f")
    gradient = strength(target)
    fields = []
    for tex in textures:
        xy = coords[:, :, :2] * tex.width - 0.5
        rgb = cv2.remap(np.asarray(tex)[::-1].astype("f"), xy, None, cv2.INTER_LINEAR)
        fields.append(
            np.stack([abs(rgb - target).mean(2), abs(strength(rgb) - gradient)], axis=2)
        )
    changes = []
    for center, size, _ in areas:
        x, y = np.rint(center).astype(int)
        w, h = np.maximum(size, 5)
        region = np.s_[max(0, y - h) : y + h, max(0, x - w) : x + w]
        mask = valid[region]
        if mask.sum() < 20:
            continue
        delta = (fields[1][region][mask] - fields[0][region][mask]).mean(0).tolist()
        changes.append(
            dict(delta=delta, overlap=footprint(target[region], rgb[region], mask))
        )
    return changes


def allow(scores, changes):
    if not trial(scores):
        return False
    return all(
        len(row["delta"]) == 2
        and np.isfinite(row["delta"]).all()
        and max(row["delta"]) <= 0
        and (row["overlap"] is None or 0.65 <= row["overlap"] <= 1)
        for row in changes
    )


def level(folder, stem, rejection=None):
    def reject(reason):
        if rejection is not None:
            rejection.update(
                reason=reason, level=["model", "model-lod1", "model-lod2"].index(stem)
            )
        return None, None

    mesh = load_paint_mesh(folder / (stem + ".glb"))
    old = mesh.visual.material.baseColorTexture.convert("RGB")
    transforms = {}
    fitted = align(mesh, folder, 512, transforms=transforms)
    cameras = parallel_cameras(mesh, folder, fitted=fitted)
    with Image.open(folder / "diagnostics" / (stem + "-conflicts.png")) as im:
        variants, stats = project(
            mesh, cameras, np.asarray(im.convert("RGB")), spread=True
        )
    if stats["unlinked"]:
        return reject("coverage")
    from .facial_ink import preserve

    new, ink = preserve(mesh, folder, variants["spread"], fixed=(fitted, transforms))
    if ink is not None:
        stats["facial_ink"] = ink
    refs = {r: np.asarray(im) for r, (im, _, _) in cameras.items()}
    scores = assess(
        mesh,
        refs,
        dict(original=old, detail=new),
        {},
        {},
        cameras={r: (None, m) for r, (_, _, m) in cameras.items()},
    )
    if not trial(scores):
        return reject("views")
    eyes = detect(references(folder)) or {}
    eye_checks = {}
    renderer = SurfaceRenderer(mesh, uv_pass=True)
    changes = []
    try:
        for role, (_, _, matrix) in cameras.items():
            coords = renderer.render(matrix, 512, positions=True)
            if role in eyes:
                ok, eye_checks[role] = check(
                    refs[role], coords, [old, new], eyes[role], transforms[role]
                )
                if not ok:
                    return reject("eyes")
            changes.extend(check_marks(refs[role], coords, [old, new]))
    finally:
        renderer.close()
    if not allow(scores, changes):
        return reject("marks")
    stats.update(
        selected="parallel",
        eye_checks=eye_checks,
        mark_deltas=changes,
        scores=dict(
            original=scores["original"].tolist(), parallel=scores["detail"].tolist()
        ),
    )
    return stats, dict(original=old, parallel=new)
