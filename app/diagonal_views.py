"""Check the supplied oblique views without moving vertices or editing the references."""

import numpy as np

from .coherent_control import ANGLES, known_cameras
from .texturing import SurfaceRenderer, pose_matrix

PAIRS = (("front_left", "front_right"), ("back_left", "back_right"))


def matrix(orbit, angle, elevation, ortho=False):
    target = np.asarray(orbit["target"])
    radius = np.linalg.norm(np.asarray(orbit["position"]) - target)
    a, e = np.deg2rad([angle, elevation])
    eye = target + radius * np.array(
        [np.sin(a) * np.cos(e), np.sin(e), np.cos(a) * np.cos(e)]
    )
    projection = pose_matrix(eye, target, (0, 1, 0), orbit["fov"])
    if ortho:
        projection[:2] /= radius
        projection[2, :3] = (target - eye) / (radius * radius)
        projection[2, 3] = -projection[2, :3] @ target
        projection[3] = (0, 0, 0, 1)
    return projection


def crop(image, size):
    import cv2

    y, x = np.where(image[:, :, 3] > 127)
    if len(x) < 64:
        raise ValueError("empty view")
    span = max(np.ptp(x), np.ptp(y))
    center = np.array([x.max() + x.min(), y.max() + y.min()]) / 2
    scale = (size - 8) / span
    transform = np.column_stack([np.eye(2) * scale, (size - 1) / 2 - center * scale])
    return cv2.warpAffine(image, transform, (size, size))


def metrics(ref, view):
    import cv2

    a, b = ref[:, :, 3] > 127, view[:, :, 3] > 127
    interior = cv2.erode((a & b).astype("uint8"), np.ones((5, 5), "uint8")).astype(bool)
    if interior.sum() < 100:
        raise ValueError("insufficient overlap")
    iou = float((a & b).sum() / (a | b).sum())
    rgb = float(np.abs(view[interior, :3].astype(float) - ref[interior, :3]).mean())
    return dict(iou=iou, rgb=rgb, cost=1 - iou + rgb / 255)


def decision(direct, opposite):
    # Require reciprocal evidence, not an ambiguous single profile.
    return (
        all(
            a["cost"] - b["cost"] > 0.025
            and a["rgb"] - b["rgb"] > 2
            and b["iou"] >= a["iou"] - 0.005
            for a, b in zip(direct, opposite, strict=True)
        )
        and len(direct) == 2
    )


def calibrated(mesh, report):
    cameras = known_cameras(mesh)
    changed = []
    for pair in report.values():
        if pair.get("review_order"):
            continue
        for role, row in pair.get("views", {}).items():
            base, pick = row["base"], row["direct"]
            if pick["iou"] - base["iou"] < 0.01 or pick["rgb"] > base["rgb"]:
                continue
            orbit = cameras[role][0]
            cameras[role] = (
                orbit,
                matrix(
                    orbit,
                    ANGLES[role] + pick["yaw"],
                    pick["elevation"],
                    pick["orthographic"],
                ),
            )
            changed.append(role)
    return cameras, changed


def refine(mesh, refs, obs, report):
    from .regional_projection import propose, assess, semantic_regions
    from .paint_guard import compare

    cameras, changed = calibrated(mesh, report)
    result = dict(applied=False, adjusted_views=changed)
    if (
        not changed
        or set(report) != {"front", "back"}
        or any(
            pair.get("review_order") or not pair.get("views")
            for pair in report.values()
        )
    ):
        return result
    material = mesh.visual.material
    original = material.baseColorTexture
    if original is None or original.mode != "RGB" or original.width != original.height:
        return result
    try:
        obs = semantic_regions(dict(obs, adaptive_paint=True))
        _, options = propose(mesh, refs, obs, cameras=cameras)
        variants = {"original": original, **options}
        face = {}
        scores = assess(mesh, refs, variants, obs, face, cameras=cameras)
        nominal = {}
        static = assess(mesh, refs, variants, obs, nominal)
        checks = result["checks"] = {}
        best = None
        for name in options:
            checks[name] = pair = [
                compare(data["original"], data[name], faces["original"], faces[name])
                for data, faces in ((scores, face), (static, nominal))
            ]
            if not all(c["accepted"] for c in pair):
                continue
            gain = -max(c["mean_delta"][0] for c in pair)
            if gain > 0.05 and (best is None or gain > best[0]):
                best = (gain, name)
        if best:
            result["candidate"] = best[1]
            material.baseColorTexture = variants[best[1]]
            result["applied"] = True
    except ValueError:
        result["reason"] = "insufficient evidence"
    return result


def diagnose(mesh, refs):
    orbit = known_cameras(mesh)["front"][0]
    renderer = SurfaceRenderer(mesh)
    result = {}
    try:
        for pair in PAIRS:
            try:
                candidates = {}
                for role in pair:
                    for yaw in (-15, -7.5, 0, 7.5, 15):
                        for elev in (0, 8, 16, 24):
                            angle = ANGLES[role] + yaw
                            for ortho in (False, True):
                                rendered = renderer.render(
                                    matrix(orbit, angle, elev, ortho), 192
                                )
                                candidates[role, yaw, elev, ortho] = crop(
                                    np.uint8(rendered.clip(0, 1) * 255), 160
                                )
                rows = {}
                for label in pair:
                    target = crop(refs[label], 160)
                    verify = crop(refs[label], 352)

                    def evaluate(option):
                        r, yaw, elev, ortho = option
                        angle = ANGLES[r] + yaw
                        im = renderer.render(matrix(orbit, angle, elev, ortho), 448)
                        value = metrics(
                            verify, crop(np.uint8(im.clip(0, 1) * 255), 352)
                        )
                        return dict(
                            value, yaw=yaw, elevation=elev, role=r, orthographic=ortho
                        )

                    base = evaluate((label, 0, 8, False))
                    best = {}
                    for role in pair:
                        options = [k for k in candidates if k[0] == role]
                        pick = min(
                            options,
                            key=lambda k: metrics(target, candidates[k])["cost"],
                        )
                        best[role] = evaluate(pick)
                    opposite = pair[1] if label == pair[0] else pair[0]
                    rows[label] = dict(
                        base=base, direct=best[label], opposite=best[opposite]
                    )
                swap = decision(
                    [r["direct"] for r in rows.values()],
                    [r["opposite"] for r in rows.values()],
                )
                result[pair[0].split("_")[0]] = dict(review_order=swap, views=rows)
            except ValueError as exc:
                result[pair[0].split("_")[0]] = dict(reason=str(exc))
    finally:
        renderer.close()
    return result
