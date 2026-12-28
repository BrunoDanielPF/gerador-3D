"""Local facial landmarks for multiview correspondence trials."""

import numpy as np
from PIL import Image


def detector():
    import torch
    from app.parts import PART_MODEL, PART_REVISION
    from transformers import AutoProcessor, AutoModelForZeroShotObjectDetection

    processor = AutoProcessor.from_pretrained(
        PART_MODEL, revision=PART_REVISION, local_files_only=True
    )
    model = AutoModelForZeroShotObjectDetection.from_pretrained(
        PART_MODEL, revision=PART_REVISION, use_safetensors=True, local_files_only=True
    ).eval()

    def locate(path, head=None):
        with Image.open(path) as src:
            rgba = src.convert("RGBA")
        box = np.array([0, 0, *rgba.size])
        if head is not None:
            a, b, c, d = head
            pad = 0.16 * max(c - a, d - b)
            box = np.rint([a - pad, b - pad, c + pad, d + pad]).astype(int)
            rgba = rgba.crop(tuple(box))
        image = Image.new("RGB", rgba.size, "white")
        image.paste(rgba, mask=rgba.getchannel("A"))
        inputs = processor(
            images=image, text="an eye. a mouth. a nose. a muzzle.", return_tensors="pt"
        )
        with torch.inference_mode():
            result = model(**inputs)
        found = processor.post_process_grounded_object_detection(
            result,
            inputs.input_ids,
            threshold=0.18,
            text_threshold=0.18,
            target_sizes=[image.size[::-1]],
        )[0]
        records = []
        for b, s, label in zip(
            found["boxes"], found["scores"], found["text_labels"], strict=True
        ):
            bb = (b.numpy().reshape(2, 2) + box[:2]).ravel()
            if label and np.all(bb[2:] > bb[:2]):
                records.append(
                    dict(
                        label=label, box=bb.round(2).tolist(), score=round(float(s), 4)
                    )
                )
        return records

    return locate


def candidates(items, transform):
    result = []
    scale, shift = transform
    for item in sorted(items, key=lambda i: -i["score"]):
        tag = item["label"]
        kind = (
            "eye"
            if "eye" in tag
            else "mouth"
            if "mouth" in tag
            else "nose"
            if "nose" in tag or "muzzle" in tag
            else None
        )
        if not kind or item["score"] < 0.23:
            continue
        box = np.array(item["box"]).reshape(2, 2) * scale + shift
        center = box.mean(0)
        wh = box[1] - box[0]
        if wh.min() < 4 or wh.max() > 135 or not 0.33 < wh[0] / wh[1] < 2.35:
            continue
        if any(
            k == kind and np.linalg.norm(c - center) < min(w.max(), wh.max()) * 0.38
            for k, c, w in result
        ):
            continue
        result.append((kind, center, wh))
    return result


def front_landmarks(items):
    pairs = []
    for kind, a, w in items:
        if kind != "eye":
            continue
        for tag, b, h in items:
            if tag != "eye" or (a[0] - 256) * (b[0] - 256) >= 0:
                continue
            span = b[0] - a[0]
            if not 1.15 * max(w[0], h[0]) < span < 4.5 * min(w[0], h[0]):
                continue
            if (
                abs(a[1] - b[1]) > 0.14 * span
                or abs((a[0] + b[0]) / 2 - 256) > 0.18 * span
            ):
                continue
            if np.min(np.minimum(w / h, h / w)) < 0.62:
                continue
            pair = [("eye", a, w), ("eye", b, h)]
            for target in ["mouth", "nose"]:
                for name, c, d in items:
                    if name != target or d.max() > 1.25 * span:
                        continue
                    if (
                        abs(c[0] - (a[0] + b[0]) / 2) < 0.2 * span
                        and 0.1 * span < c[1] - a[1] < 1.25 * span
                    ):
                        if any(
                            np.linalg.norm(u - c) < min(w2.max(), d.max()) * 0.5
                            for _, u, w2 in pair
                        ):
                            continue
                        pair.append((name, c, d))
                        break
            pairs.append(pair)
    return pairs[0] if len(pairs) == 1 else []


def links(front, depth, matrix, items, side):
    anchors = []
    for index, (name, center, wh) in enumerate(front):
        if name == "eye" and index != side:
            continue
        x, y = np.rint(center).astype(int)
        if not (0 <= x < 512 and 0 <= y < 512 and depth[y, x, 3] > 0.5):
            continue
        point = depth[y, x, :3]
        target = (matrix[:2, :3] @ point + matrix[:2, 3]) * [256, -256] + 255.5
        possible = []
        for kind, c, w in items:
            if kind != name or np.min(np.minimum(w / wh, wh / w)) < 0.52:
                continue
            delta = c - target
            if abs(delta[1]) > 0.42 * wh[1] or np.linalg.norm(delta) > 0.88 * wh.max():
                continue
            possible.append(
                (
                    np.linalg.norm(delta) / wh.max() + np.linalg.norm(np.log(w / wh)),
                    c,
                    w,
                )
            )
        if possible:
            _, c, w = min(possible, key=lambda p: p[0])
            anchors.append((name, target, c, w))
    return anchors


def remap(ref, anchors):
    import cv2

    y, x = np.indices(ref.shape[:2], dtype=np.float32)
    weights = np.zeros_like(x)
    displacement = np.zeros((*x.shape, 2), dtype="f")
    for _, target, c, w in anchors:
        radius = w.max()
        dx, dy = c - target
        length = np.hypot(dx, dy)
        if length < 0.5:
            continue
        # Preserve the full displacement on the feature, taper along its travel.
        along = ((x - target[0]) * dx + (y - target[1]) * dy) / length
        across = ((x - target[0]) * dy - (y - target[1]) * dx) / length
        lateral = np.clip((np.abs(across) / radius - 0.32) / 0.45, 0, 1)
        falloff = np.clip(
            (np.abs(along) - 0.4 * radius) / max(length * 1.65, 0.8 * radius), 0, 1
        )
        weight = (1 - lateral * lateral * (3 - 2 * lateral)) * (
            1 - falloff * falloff * (3 - 2 * falloff)
        )
        displacement += weight[:, :, None] * (c - target)
        weights += weight
    shift = displacement / np.maximum(weights[:, :, None], 1.0)
    warped = cv2.remap(ref, x + shift[:, :, 0], y + shift[:, :, 1], cv2.INTER_LINEAR)
    warped[(ref[:, :, 3] < 245) | (warped[:, :, 3] < 245)] = ref[
        (ref[:, :, 3] < 245) | (warped[:, :, 3] < 245)
    ]
    return warped


def register(mesh, folder, records):
    from app.texturing import SurfaceRenderer
    from private_studio.silhouette import align

    transforms = {}
    views = align(mesh, folder, 512, transforms=transforms)
    front = front_landmarks(candidates(records["front"], transforms["front"]))
    if not front:
        return views, {}
    rr = SurfaceRenderer(mesh, clay=True)
    try:
        depth = rr.render(views["front"][0], 512, positions=True)
    finally:
        rr.close()
    data = {}
    for role, side in [
        ("front_left", 1),
        ("front_right", 0),
        ("left", 1),
        ("right", 0),
    ]:
        matrix, ref = views[role]
        anchors = links(
            front,
            depth,
            matrix,
            candidates(records.get(role, []), transforms[role]),
            side,
        )
        if not any(a[0] == "eye" for a in anchors):
            continue
        data[role] = anchors
    if not all(r in data for r in ("front_left", "front_right")):
        return views, {}
    for role, anchors in data.items():
        matrix, ref = views[role]
        views[role] = matrix, remap(ref, anchors)
    return views, data


def eye_depth(views, anchors):
    """Triangulate the common shift along the frontal ray using both diagonals."""
    direction = -views["front"][0][2, :3]
    direction = direction / np.linalg.norm(direction)
    shifts = []
    for role in ("front_left", "front_right"):
        matches = [a for a in anchors.get(role, []) if a[0] == "eye"]
        if len(matches) != 1:
            return None
        _, target, c, w = matches[0]
        px = views[role][0][:2, :3] @ direction * [256, -256]
        if abs(px[0]) < 1e-5:
            return None
        shift = float((c - target) @ px / (px @ px))
        if np.linalg.norm(target + px * shift - c) > 0.22 * w.max():
            return None
        shifts.append(shift)
    if shifts[0] * shifts[1] <= 0 or min(map(abs, shifts)) < 0.45 * max(
        map(abs, shifts)
    ):
        return None
    return float(np.mean(shifts)), direction


def reframed(source, target, views):
    """Predict the centered diagonal fit used by render_beta without refitting references."""
    ratio = np.linalg.norm(source.extents) / np.linalg.norm(target.extents)
    out = {}
    for role, (matrix, ref) in views.items():
        new = matrix.copy()
        new[:3, :3] *= ratio
        new[:3, 3] = -new[:3, :3] @ target.bounds.mean(0)
        out[role] = (new, ref)
    return out


def adjust_depth(
    mesh, views, anchors, records, transform, factor, *, width_in_spans=None
):
    from private_studio.silhouette import geometry

    fit = eye_depth(views, anchors)
    if not fit or not 0 < factor <= 1:
        return None
    shift, axis = fit
    eyes = front_landmarks(candidates(records["front"], transform))
    if not eyes:
        return None
    a, b = eyes[0][1], eyes[1][1]
    span = np.linalg.norm(b - a)
    matrix = views["front"][0]
    vertices = np.asarray(mesh.vertices)
    pixels = (vertices @ matrix[:2, :3].T + matrix[:2, 3]) * [256, -256] + 255.5
    relative = (pixels - (a + b) * 0.5) / span
    radial = np.exp(-0.5 * ((relative / [1.0, 0.85]) ** 2).sum(1))
    if width_in_spans is not None:
        if not 0.2 <= width_in_spans <= 0.8:
            raise ValueError("Invalid landmark radius")
        distances = [np.sum(((pixels - c) / span) ** 2, axis=1) for c in (a, b)]
        radial = np.exp(-0.5 * np.minimum(*distances) / width_in_spans**2)
    depth = vertices @ axis
    width = np.ptp(depth)
    if width < 1e-8:
        return None
    t = np.clip((depth - depth.min()) / width, 0, 1)
    # t depends only on depth. A positive derivative keeps each ray ordered.
    delta = np.clip(shift * factor, -0.32 * width, 0.32 * width)
    trial = mesh.copy()
    trial.vertices = vertices + (delta * radial * t * t * (3 - 2 * t))[:, None] * axis
    if not geometry(trial).is_volume:
        return None
    if np.min((trial.face_normals * mesh.face_normals).sum(1)) <= 0:
        return None
    return trial
