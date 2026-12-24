"""Conservative semantic masks on the final UV surface. Unknown pixels stay unowned."""

import numpy as np
from PIL import Image
from scipy.spatial import cKDTree
from scipy.ndimage import binary_dilation
from .portrait import portrait
from .face_regions import detect_regions
from .texturing import rasterize_uv

COLORS = {
    "eyes": (49, 221, 250),
    "skin": (254, 168, 96),
    "muzzle": (236, 93, 171),
    "hair": (158, 122, 252),
    "clothing": (84, 213, 145),
}


def box(items, label):
    candidates = [a for a in items if a["label"] == label and a["score"] >= 0.26]
    if not candidates:
        return None
    x, y, u, v = max(candidates, key=lambda a: a["score"])["box"]
    if 0 <= x < u <= 512 and 0 <= y < v <= 512:
        return np.array([x, y, u, v])


def features(plan, obs):
    if not plan:
        return
    views = obs["views"]
    images = {r: Image.fromarray(z[0]) for r, z in plan["refs"].items()}
    heads = {r: box(views[r], "a head") for r in ("front", "left", "right")}
    if any(h is None for h in heads.values()):
        return
    human = portrait(images["front"], views)
    marks = human or detect_regions(images, heads)
    if not marks:
        return
    l, t, r, b = heads["front"]
    if not (36 < r - l < 200 and 36 < b - t < 180 and b < 256):
        return
    eyes = np.array(marks["eyes"])
    cx, cy = eyes.reshape(-1, 2).mean(0)
    front = plan["refs"]["front"][0][:, :, :3].astype(float)
    cloth = box(views["front"] + obs["head_zones"]["front"], "scarf")
    if cloth is not None and not (
        cloth[1] > cy and cloth[3] < b + (b - t) * 1.55 and cloth[0] < cx < cloth[2]
    ):
        cloth = None
    return dict(
        eyes=eyes,
        head=heads["front"],
        whiskers="whiskers" in marks,
        human=bool(human),
        cloth=cloth,
        front=front,
        cx=cx,
        cy=cy,
    )


def classify(mesh, plan, marks):
    tex = np.array(mesh.visual.material.baseColorTexture)[::-1].copy()
    pos, norm = rasterize_uv(
        mesh, mesh.faces, mesh.visual.uv, np.arange(len(mesh.vertices)), len(tex)
    )
    _, alpha, top, height = plan["refs"]["front"]
    l, t, r, b = marks["head"]
    w, h = r - l, b - t
    cx, cy = marks["cx"], marks["cy"]
    cloth = marks["cloth"]
    low = max(b, cloth[3] if cloth is not None else b)
    y = top + (mesh.bounds[1, 1] - pos[:, :, 1]) * height / mesh.extents[1]
    keep = (pos[:, :, 3] > 0) & (y >= t) & (y <= low)
    xyz = pos[keep][:, :3].astype(float)
    rgb = tex[keep].astype(float)
    xs = np.where(alpha)[1]
    x = xs.min() + (xyz[:, 0] - mesh.bounds[0, 0]) * np.ptp(xs) / mesh.extents[0]
    y = y[keep]
    z = xyz[:, 2]
    face = (abs(x - cx) < w * 0.46) & (y > cy - h * 0.12) & (y < b)
    if face.sum() < 100:
        return
    pivot = np.median(z[face])
    forward = (z > pivot) & (norm[keep][:, 2] > -0.12)
    ref = marks["front"]
    yy, xx = np.indices(ref.shape[:2])
    samples = {}

    def add(name, mask, source):
        colors = ref[source]
        if len(colors) >= 12 and mask.sum() >= 20:
            samples[name] = (mask, colors)

    def eyes(u, v):
        mask = np.zeros(u.shape, bool)
        for a, c, d, e in marks["eyes"]:
            mask |= (abs(u - (a + d) / 2) < 0.68 * (d - a) + 0.042 * w) & (
                abs(v - (c + e) / 2) < 0.65 * (e - c) + 0.015 * h
            )
        return mask

    eye = eyes(x, y) & forward
    if not all(
        ((rgb[:, 0] < 115) & eye & side).sum() >= 8 for side in (x < cx, x > cx)
    ):
        return
    add("eyes", eye & (rgb[:, 0] < 115), eyes(xx, yy) & (ref[:, :, 0] < 105))

    def cheek(u, v):
        return (
            (abs(u - cx) < 0.4 * w)
            & (abs(u - cx) > 0.24 * w)
            & (v > cy)
            & (v < cy + 0.16 * h)
        )

    cheeks = ref[cheek(xx, yy)]
    if not len(cheeks):
        return
    tone = np.percentile(cheeks, 65, axis=0)

    def snout(u, v):
        return ((u - cx) / (0.255 * w)) ** 2 + (
            (v - (cy + b) * 0.5) / ((b - cy) * 0.48)
        ) ** 2 < 1

    muzzle = snout(x, y) & forward & ~eye
    if not marks["human"]:
        if "hat" not in plan["bands"] and marks["whiskers"]:
            muzzle &= y < cy + 0.24 * h
        dark = ref[:, :, 0] < tone[0] - 32
        add(
            "muzzle",
            muzzle & (rgb[:, 0] < tone[0] - 24),
            snout(xx, yy) & dark & (yy < cy + (0.24 if marks["whiskers"] else 1) * h),
        )
    skin = face & forward & ~eye & (np.linalg.norm(rgb - tone, axis=1) < 56)
    if not marks["human"]:
        skin &= ~muzzle
    add("skin", skin, cheek(xx, yy) & (np.linalg.norm(ref - tone, axis=2) < 48))
    if marks["human"] and "hair" in plan["bands"]:
        lo, hi = plan["bands"]["hair"]
        back, mask, start, extent = plan["refs"]["back"]
        region = (
            (abs(xx - 256) < 0.42 * w)
            & (yy > start + lo * extent)
            & (yy < start + hi * extent)
            & mask
        )
        strands = back[:, :, :3][region & (back[:, :, 0] < 110)].astype(float)
        rear = (
            (abs(x - cx) < 0.48 * w)
            & (y > top + (lo + 0.026) * height)
            & (y < top + hi * height)
            & (z < pivot)
            & (rgb[:, 0] < 115)
        )
        if len(strands) > 40 and rear.sum() > 40:
            samples["hair"] = (rear, strands)
    if cloth is not None:
        a, c, d, e = cloth

        def garment(u, v):
            return (u > a) & (u < d) & (v > max(c, b - 0.08 * h)) & (v < e)

        fabric = ref[garment(xx, yy)]
        if len(fabric) > 100:
            bins, count = np.unique(
                fabric.astype(int) // 32, axis=0, return_counts=True
            )
            base = bins[count.argmax()] * 32 + 16
            add(
                "clothing",
                garment(x, y)
                & (y > b if marks["human"] else True)
                & ((z > pivot) if not marks["human"] else (abs(x - cx) < 0.57 * w))
                & (np.linalg.norm(rgb - base, axis=1) < 58),
                garment(xx, yy) & (np.linalg.norm(ref - base, axis=2) < 50),
            )
    return tex, keep, xyz, rgb, samples


def protect_edges(mesh, size):
    # Leave all texels in the bilinear footprint of a UV cut untouched.
    pairs, count = np.unique(mesh.edges_sorted, axis=0, return_counts=True)
    endpoints = mesh.visual.uv[pairs[count == 1]] * size
    border = np.zeros((size, size), bool)
    if not len(endpoints):
        return border
    a, b = endpoints.transpose(1, 0, 2)
    steps = np.ceil(np.max(abs(b - a), axis=1) * 2).astype(int) + 1
    ix = np.repeat(np.arange(len(a)), steps)
    u = (np.arange(len(ix)) - np.repeat(np.cumsum(steps) - steps, steps)) / steps[ix]
    pix = np.clip((a[ix] + (b - a)[ix] * u[:, None]).astype(int), 0, size - 1)
    border[pix[:, 1], pix[:, 0]] = True
    return binary_dilation(border, np.ones((3, 3)))


def restore_eye(xyz, colors, center, scale):
    # Require a dark counterpart AND surrounding pigment on the same eye.
    reflected = xyz.copy()
    reflected[:, 0] = 2 * center - reflected[:, 0]
    tree = cKDTree(xyz)
    distance, other = tree.query(reflected)
    _, near = tree.query(xyz, k=7)
    dark = colors[:, 0] < 85
    use = (distance < scale * 0.007) & dark[other] & (dark[near].sum(1) >= 5) & ~dark
    result = colors.copy()
    result[use] = np.maximum(colors[use] - 10, colors[other[use]])
    return result


def loss(rgb, reference):
    # Equal weight to highlights and shadows at matching brightness quantiles.
    return float(
        np.abs(
            np.percentile(rgb, [20, 50, 80], axis=0)
            - np.percentile(reference, [20, 50, 80], axis=0)
        ).mean()
    )


def paint(mesh, plan, marks, preview=False):
    if (
        not marks
        or mesh.visual.material.baseColorTexture.width
        != mesh.visual.material.baseColorTexture.height
    ):
        return dict(applied=False)
    info = classify(mesh, plan, marks)
    if not info:
        return dict(applied=False)
    tex, keep, xyz, rgb, samples = info
    protected = protect_edges(mesh, len(tex))[keep]
    stats = {}
    result = rgb.copy()
    for name, (use, ref) in samples.items():
        if preview:
            result[use] = COLORS[name]
            continue
        source = rgb[use]
        train, check, audit = ref[::3], ref[1::3], ref[2::3]
        fixed = protected[use]
        baseline = loss(source, check)
        best = baseline
        strategy = "keep"
        diff = np.median(train, 0) - np.median(source, 0)
        options = ["tint", "contrast"]
        if name == "eyes":
            options.append("mirror")
        for method in options:
            step = (
                diff
                if method == "tint"
                else diff + 0.18 * (source - np.median(source, 0))
            )
            candidate = np.rint(np.clip(source + np.clip(step, -10, 10), 0, 255))
            if method == "mirror":
                axis = np.mean([np.percentile(xyz[use, 0], q) for q in (10, 90)])
                candidate = restore_eye(xyz[use], source, axis, mesh.extents[1])
            candidate[fixed] = source[fixed]
            score = loss(candidate, check)
            if (
                score < best
                and score < baseline * 0.93
                and loss(candidate, train) < loss(source, train)
                and loss(candidate, audit) <= loss(source, audit)
            ):
                best = score
                strategy = method
                result[use] = candidate
        stats[name] = dict(
            count=int(use.sum()),
            method=strategy,
            before=loss(source, audit),
            after=loss(result[use], audit),
        )
    changed = np.any(result != rgb, axis=1)
    if changed.any():
        tex[keep] = result.astype(np.uint8)
        mesh.visual.material.baseColorTexture = Image.fromarray(tex[::-1])
    return dict(applied=bool(changed.any()), regions=stats, changed=int(changed.sum()))
