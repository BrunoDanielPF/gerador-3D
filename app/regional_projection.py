"""Local registration on visible surfaces. No vertex changes or UV repacking."""

import numpy as np
from PIL import Image
from scipy.ndimage import binary_erosion, gaussian_filter, sobel
from .texturing import SurfaceRenderer
from .coherent_control import known_cameras, CARDINALS
from .surface_materials import protect_edges


def grid(alpha):
    y, x = np.where(alpha)
    if len(x) < 100:
        raise ValueError("Missing silhouette")
    return np.array([(x.min() + x.max()) * 0.5, (y.min() + y.max()) * 0.5]), max(
        np.ptp(x), np.ptp(y)
    )


def strength(rgb):
    g = rgb.mean(2)
    return np.hypot(sobel(g, 0), sobel(g, 1)) / 8


def wheel_support(views):
    """Require a pair of separated, comparable wheels in each profile."""
    for role in ("left", "right"):
        pairs = []
        for item in views.get(role, []):
            if item["score"] < 0.26 or item["label"] != "a car wheel":
                continue
            x, y, u, v = item["box"]
            w, h = u - x, v - y
            if min(w, h) >= 32 and 0.65 * h <= w <= 1.45 * h:
                pairs.append(((x + u) / 2, v, w))
        if not any(
            abs(x - u) > max(w, h)
            and abs(y - v) < min(w, h) * 0.4
            and min(w, h) > max(w, h) * 0.6
            for x, y, w in pairs
            for u, v, h in pairs
        ):
            return False
    return True


def semantic_regions(obs):
    wheels = wheel_support(obs["views"])

    def keep(item):
        label = item["label"]
        if "wheel" in label:
            return wheels and label == "a car wheel"
        return "teapot" not in label or label == "a teapot"

    return {
        **obs,
        "wheel_support": wheels,
        **{
            group: {
                role: [i for i in items if keep(i)]
                for role, items in obs.get(group, {}).items()
            }
            for group in ("views", "head_zones")
        },
    }


def adaptive_gain(rendered, reference):
    # Compare local edge energy, damping already over-contrasted regions.
    source = gaussian_filter(strength(reference), 4)
    current = gaussian_filter(strength(rendered), 4)
    return np.clip(0.27 + 1.8 * (source - current) / (current + 3), -0.35, 0.85)


def align(color, ref, items, prioritize=False):
    import cv2

    # Reference detections are first expressed in the shared frame.
    score = np.zeros(color.shape[:2], np.float32)
    target = ref.copy()
    gray = strength(color).astype("f")
    pattern = strength(ref[:, :, :3]).astype("f")
    offsets = []
    for label, (x, y, u, v) in items:
        h, w = v - y, u - x
        if min(w, h) < 6 or max(w, h) > 180:
            continue
        pad = max(3, min(14, round(max(h, w) * 0.15)))
        if min(x, y) < pad or max(u, v) + pad > len(gray):
            continue
        patch = pattern[y:v, x:u]
        if patch.std() < 4:
            continue
        values = cv2.matchTemplate(
            gray[y - pad : v + pad, x - pad : u + pad], patch, cv2.TM_CCOEFF_NORMED
        )
        _, best, _, (i, j) = cv2.minMaxLoc(values)
        dx, dy = i - pad, j - pad
        if best < 0.35 or best < values[pad, pad] + 0.04:
            continue
        if max(abs(dx), abs(dy)) == pad:
            continue
        dest = np.s_[y + dy : v + dy, x + dx : u + dx]
        priority = best + int(prioritize and label in ("eye contour", "muzzle"))
        select = score[dest] < priority
        target[dest][select] = ref[y:v, x:u][select]
        score[dest][select] = priority
        offsets.append([label, dx, dy, round(best, 3)])
    return target, offsets


def observe(mesh, refs, obs, size=512, *, cameras=None):
    import cv2

    renderer = SurfaceRenderer(mesh, uv_pass=True)
    try:
        for role, (_, matrix) in (cameras or known_cameras(mesh)).items():
            color = renderer.render(matrix, size)[:, :, :3] * 255
            uv = renderer.render(matrix, size, positions=True)
            mask = uv[:, :, 3] > 0.5
            c, r = grid(mask)
            rgba = refs[role]
            center, width = grid(rgba[:, :, 3] > 127)
            scale = r / width
            transform = np.column_stack([np.eye(2) * scale, c - center * scale])
            ref = cv2.warpAffine(rgba, transform, (size, size)).astype("f")
            boxes = []
            for item in obs["views"][role] + obs.get("head_zones", {}).get(role, []):
                if item["score"] < 0.26:
                    continue
                box = np.array(item["box"]).reshape(2, 2)
                boxes.append(
                    (
                        item["label"],
                        np.rint((box - center) * scale + c).astype(int).ravel(),
                    )
                )
            aligned, offsets = align(
                color, ref, boxes, obs.get("adaptive_paint", False)
            )
            use = binary_erosion(
                mask & (ref[:, :, 3] > 200) & (aligned[:, :, 3] > 200), iterations=3
            )
            if use.sum() < 1000:
                raise ValueError("Insufficient paired area")
            yield (
                role,
                uv[use, :2],
                color,
                ref[:, :, :3],
                aligned[:, :, :3],
                use,
                offsets,
            )
    finally:
        renderer.close()


def propose(mesh, refs, obs, *, cameras=None):
    image = np.array(mesh.visual.material.baseColorTexture)[::-1].copy()
    size = len(image)
    base = image.reshape(-1, 3).astype("f")
    protect = protect_edges(mesh, size).ravel()
    anchors = np.zeros((size * size, 4), "f")
    total = np.zeros((size * size, 8), "f")
    enhanced = obs.get("adaptive_paint", False)
    adaptive = np.zeros(len(base), "f")
    shifts = {}
    front = np.zeros(len(base), bool)
    for role, uv, rgb, ref, aligned, use, offsets in observe(
        mesh, refs, obs, cameras=cameras
    ):
        shifts[role] = offsets
        color = rgb[use]
        high = color - gaussian_filter(rgb, (1, 1, 0))[use]
        if enhanced:
            detail = adaptive_gain(rgb, aligned)[use] * high.mean(1).clip(-20, 20)

        def local(field):
            den = gaussian_filter(use.astype("f"), 2)[use]
            return (
                gaussian_filter(field * use[:, :, None], (2, 2, 0))[use] / den[:, None]
            )

        diff = local((ref - rgb).clip(-25, 25))
        guided = local((aligned - rgb).clip(-25, 25))
        # Bound the influence of projections across inconsistent materials.
        values = np.column_stack(
            [
                np.clip(diff, -25, 25),
                np.clip(guided, -25, 25),
                high.mean(1).clip(-20, 20),
                np.ones(len(color)),
            ]
        ).astype("f")
        xy = uv * size - 0.5
        ij = np.floor(xy).astype(int)
        frac = xy - ij
        for ox, oy in ((0, 0), (1, 0), (0, 1), (1, 1)):
            x, y = (ij + [ox, oy]).clip(0, size - 1).T
            w = (1 - abs(frac[:, 0] - ox)) * (1 - abs(frac[:, 1] - oy))
            if role == "front":
                front[y * size + x] = True
            if role in CARDINALS:
                np.add.at(
                    anchors,
                    y * size + x,
                    np.column_stack([values[:, :3], values[:, 7]]) * w[:, None],
                )
            np.add.at(total, y * size + x, values * w[:, None])
            if enhanced:
                np.add.at(adaptive, y * size + x, detail * w)
    covered = total[:, 7] > 0.08
    # Smooth the correction on each chart, leaving the underlying texture intact.
    import cv2

    layers = total.reshape(size, size, 8)
    blurred = cv2.GaussianBlur(layers, (0, 0), 1.1).reshape(-1, 8)
    total[:, :6] = blurred[:, :6] / np.maximum(blurred[:, 7:], 0.6)
    total[:, 6:7] /= np.maximum(total[:, 7:], 1.0)
    total[protect | ~covered] = 0
    adaptive[protect | ~covered] = 0
    adjusted = adaptive[:, None] / np.maximum(total[:, 7:], 1.0)

    def candidate(step):
        out = np.rint((base + step.clip(-18, 18)).clip(0, 255)).astype("uint8")
        return Image.fromarray(out.reshape(image.shape)[::-1])

    anchors = cv2.GaussianBlur(anchors.reshape(size, size, 4), (0, 0), 1.1).reshape(
        -1, 4
    )
    anchors[protect | ~covered] = 0
    core = anchors[:, :3] / np.maximum(anchors[:, 3:], 0.5)
    guided = total[:, 3:6]
    mixed = (guided + total[:, :3]) * 0.5
    high = total[:, 6:7]
    if cameras is not None:
        # A second pass already has the selected texture. Avoid sharpening twice.
        return shifts, {
            name: candidate(np.where(front[:, None], 0, step))
            for name, step in (
                ("colour", mixed * 0.60),
                ("light", guided * 0.28),
                ("detail", mixed * 0.48 + high * 0.10),
            )
        }
    return shifts, {
        name: candidate(step)
        for name, step in [
            ("anchor", core * 0.65 + guided * 0.15 + high * 0.46),
            ("register", core * 0.36 + guided * 0.47 + high * 0.49),
            ("balanced", mixed * 0.77 + high * 0.5),
            ("crisp", mixed * 0.85 + high * 0.83),
            ("adaptive", mixed * 1.08 + adjusted),
            ("adaptive_anchor", core * 0.52 + guided * 0.57 + adjusted + high * 0.18),
            ("protected", np.where(front[:, None], 0, mixed * 0.8 + high * 0.5)),
        ]
        if enhanced or not name.startswith("adaptive")
    }


def assess(mesh, refs, candidates, obs, facial, footprints=None, *, cameras=None):
    """Evaluate each texture on identical geometry from all eight directions."""
    import cv2

    results = {name: [] for name in candidates}
    renderer = SurfaceRenderer(mesh, uv_pass=True)
    try:
        for role, (_, matrix) in (cameras or known_cameras(mesh)).items():
            coords = renderer.render(matrix, 576, positions=True)
            mask = coords[:, :, 3] > 0.5
            center, span = grid(mask)
            image = refs[role]
            source, width = grid(image[:, :, 3] > 127)
            scale = span / width
            ref = cv2.warpAffine(
                image,
                np.column_stack([np.eye(2) * scale, center - source * scale]),
                (576, 576),
            ).astype("f")
            valid = binary_erosion(mask & (ref[:, :, 3] > 180), iterations=3)
            if valid.sum() < 1000:
                raise ValueError("Too little area")
            gradient = strength(ref[:, :, :3])
            ref_edges = (gradient > 18) & valid

            def distances(edges):
                return cv2.distanceTransform((~edges).astype("uint8"), cv2.DIST_L2, 5)

            distance = distances(ref_edges)
            regions = []
            if role == "front" and obs.get("adaptive_paint"):
                for item in obs["views"][role]:
                    if (
                        item["label"] not in ("a head", "eye contour", "muzzle")
                        or item["score"] < 0.26
                    ):
                        continue
                    x, y, u, v = (
                        np.clip(
                            np.rint(
                                (np.array(item["box"]).reshape(2, 2) - source) * scale
                                + center
                            ),
                            0,
                            576,
                        )
                        .astype(int)
                        .ravel()
                    )
                    region = np.s_[y:v, x:u]
                    if valid[region].sum() >= 30:
                        regions.append(region)
                        if footprints is not None:
                            footprints.append(coords[region][valid[region], :2].copy())
            for name, texture in candidates.items():
                xy = coords[:, :, :2] * texture.width - 0.5
                rgb = cv2.remap(
                    np.asarray(texture)[::-1].astype("f"), xy, None, cv2.INTER_LINEAR
                )
                delta = abs(ref[:, :, :3] - rgb).mean(2)
                detail = strength(rgb)
                if role == "front":
                    facial[name] = [
                        [
                            float(field[r][valid[r]].mean())
                            for field in (delta, abs(detail - gradient))
                        ]
                        for r in regions
                    ]
                edges = (detail > 18) & valid
                drift = (
                    np.sum(distance[edges] > 3) / max(edges.sum(), 1)
                    + np.sum(distances(edges)[ref_edges] > 3) / max(ref_edges.sum(), 1)
                ) * 0.5
                results[name].append(
                    [
                        float(delta[valid].mean()),
                        float(drift),
                        float(
                            detail[valid].mean() / max(gradient[valid].mean(), 0.001)
                        ),
                    ]
                )
    finally:
        renderer.close()
    return {k: np.array(v) for k, v in results.items()}


def prepare(folder, obs, plan):
    from .coherent_control import ANGLES

    refs = {}
    for role in ANGLES:
        with Image.open(folder / (role + ".png")) as im:
            refs[role] = np.array(im.convert("RGBA").resize((512, 512)))
    # Add stroke boxes before the broader detections. Match eye edges
    # independently of the hat, mouth or neighbouring vehicle features.
    if plan:
        from .surface_materials import features

        marks = features(plan, obs)
        if marks:
            items = []
            for eye in marks["eyes"]:
                items.append(
                    dict(label="eye contour", score=1.0, box=eye + [-4, -4, 4, 4])
                )
            if not marks["human"]:
                left, _, right, b = marks["head"]
                cx, cy = marks["cx"], marks["cy"]
                items.append(
                    dict(
                        label="muzzle",
                        score=1.0,
                        box=[
                            cx - 0.25 * (right - left),
                            cy,
                            cx + 0.25 * (right - left),
                            b,
                        ],
                    )
                )
            obs = dict(
                obs, views=dict(obs["views"], front=items + obs["views"]["front"])
            )
    return refs, obs


def winner(values, facial=None):
    base = values["original"]
    if base.shape != (8, 3) or not np.isfinite(base).all():
        return "original"
    best = "original"
    gain = 0.0
    for name, scores in values.items():
        if (
            name == "original"
            or scores.shape != base.shape
            or not np.isfinite(scores).all()
        ):
            continue
        delta = scores - base
        if facial and facial.get("original"):
            change = np.array(facial[name]) - np.array(facial["original"])
            if not np.isfinite(change).all() or (change > [0.25, 0.35]).any():
                continue
        color, edges, sharpness = delta.mean(0)
        if (
            color >= -0.25
            or edges > 0
            or sharpness < 0
            or sharpness > 0.10
            or delta[:, 0].max() > 0.05
            or delta[:, 1].max() > 0.006
            or delta[:, 2].min() < -0.01
            or delta[:, 2].max() > 0.14
        ):
            continue
        value = (
            -color
            - 110 * edges
            - (9 if facial is not None else 0)
            * (abs(scores[:, 2].mean() - 1) - abs(base[:, 2].mean() - 1))
        )
        if value > gain:
            best, gain = name, value
    return best


def preserve_regions(original, candidate, footprints, change):
    """Restore only UV footprints vetoed by the frontal check, feathering outwards."""
    import cv2

    size = original.width
    mask = np.zeros((size, size), np.uint8)
    for uv, delta in zip(footprints, change):
        if (delta > [0.25, 0.35]).any():
            x, y = np.clip((uv * size).astype(int), 0, size - 1).T
            mask[size - 1 - y, x] = 1
    if not mask.any():
        return None
    distance = cv2.distanceTransform(1 - mask, cv2.DIST_L2, 5)
    weight = np.clip((distance - 3) / 5, 0, 1)[:, :, None]
    base = np.asarray(original, dtype="f")
    return Image.fromarray(
        np.rint(base + weight * (np.asarray(candidate) - base)).astype("uint8")
    )


def select_projection(mesh, refs, obs):
    material = mesh.visual.material
    texture = material.baseColorTexture
    if texture is None or texture.mode != "RGB" or texture.width != texture.height:
        return dict(applied=False, reason="texture")
    try:
        enhanced = obs.get("adaptive_paint", False)
        if enhanced:
            obs = semantic_regions(obs)
        shifts, variants = propose(mesh, refs, obs)
        variants = {"original": texture, **variants}
        facial = {}
        footprints = []
        scores = assess(mesh, refs, variants, obs, facial, footprints)
        if footprints and winner(scores, facial) == "original":
            change = np.array(facial["adaptive_anchor"]) - facial["original"]
            retry = preserve_regions(
                texture, variants["adaptive_anchor"], footprints, change
            )
            if retry is not None:
                extra = {"adaptive_local": retry}
                scores.update(assess(mesh, refs, extra, obs, facial))
                variants.update(extra)
    except ValueError as exc:
        return dict(applied=False, reason=str(exc))
    name = winner(scores, facial if enhanced else None)
    if name != "original":
        material.baseColorTexture = variants[name]
    return dict(
        applied=name != "original",
        selected=name,
        wheel_support=obs.get("wheel_support"),
        facial=facial,
        offsets=shifts,
        roles=list(known_cameras(mesh)),
        scores={k: v.round(6).tolist() for k, v in scores.items()},
    )
