"""Experimental parametric upper assembly for a detected cargo tricycle."""

import cv2
import numpy as np
import trimesh
from scipy.optimize import differential_evolution
from .axle_fit import corners


def palette(refs):
    pixels = np.vstack([v[v[:, :, 3] > 127, :3] for v in refs.values()])
    hsv = cv2.cvtColor(pixels[None], cv2.COLOR_RGB2HSV)[0]
    h, s, v = hsv.T
    masks = {
        "wood": (h < 18) & (h >= 6) & (s > 115) & (v > 120),
        "lid": (h >= 18) & (h <= 32) & (s > 35) & (v > 160),
        "steel": (h >= 90) & (h < 130) & (s > 70) & (v >= 60) & (v < 116),
        "tyre": (h >= 90) & (h < 130) & (v < 45),
        "bag": (h >= 35) & (h < 89) & (v < 110),
        "strap": (h >= 35) & (h < 89) & (v >= 110),
        "rear": ((h < 6) | (h > 165)) & (s > 65) & (v > 96),
        "tag": (h >= 130) & (h < 165) & (s >= 25),
    }
    if any(mask.sum() < 20 for mask in masks.values()):
        raise ValueError("Required material colours not observed")
    return {
        key: np.uint8(np.median(pixels[mask], axis=0)) for key, mask in masks.items()
    }


def boxes(q):
    x, width, start, end, top, base, sx, sy, sz, hy, hz, hw, side = q
    z = (start + end) * 0.5
    d = end - start
    out = []

    def box(color, c, dim):
        out.append((color, c, dim))

    box("wood", [x, (base + top) / 2, z], [width, top - base, d])
    box("steel", [x, base - 0.023, z], [width + 0.03, 0.055, d + 0.02])
    box("lid", [x, top + 0.09, z], [width + 0.04, 0.19, d + 0.045])
    for sign in [-1, 1]:
        box("steel", [x + sign * 0.26 * width, top + 0.177, z], [0.12, 0.027, d + 0.05])
        box(
            "rear",
            [x + sign * 0.32 * width, base - 0.015, start - 0.015],
            [0.16, 0.06, 0.025],
        )
    box("steel", [x, top + 0.10, z], [width + 0.043, 0.055, d + 0.052])
    box("tag", [x - width * 0.25, (base + top) / 2, start - 0.01], [0.17, 0.21, 0.03])
    bx = x + width * 0.5 + side * 0.5 - 0.015
    box("bag", [bx, (base + top) / 2, z], [side, top - base + 0.03, 0.3])
    box("strap", [bx, top + 0.04, z], [side + 0.025, 0.09, 0.34])
    box("tyre", [sx, sy, sz], [0.24, 0.14, 0.32])
    box("steel", [sx, (sy + 0.43) / 2, sz], [0.07, sy - 0.43, 0.075])
    box("steel", [sx, hy, hz], [hw, 0.055, 0.06])
    for sign in [-1, 1]:
        box("tyre", [sx + sign * hw * 0.42, hy, hz], [hw * 0.19, 0.084, 0.09])
    box("steel", [sx, 0.595, 0.595], [0.23, 0.055, 0.105])
    return out


def links(q):
    x, _, _, _, _, _, sx, sy, sz, hy, hz, _, _ = q
    return [
        (np.array([sx, 0.566, 0.59]), np.array([sx, hy, hz]), 0.079, 0.084),
        (np.array([sx, 0.76, 0.51]), np.array([sx, 0.76, 0.68]), 0.155, 0.16),
    ]


def vertices(q):
    unit = np.array(
        [[x, y, z] for x in (-0.5, 0.5) for y in (-0.5, 0.5) for z in (-0.5, 0.5)]
    )
    b = boxes(q)
    return np.vstack(
        [
            (
                np.array([c for _, c, _ in b])[:, None, :]
                + unit * np.array([d for _, _, d in b])[:, None, :]
            ).reshape(-1, 3),
            *[corners(rail) for rail in links(q)],
        ]
    )


def build(q, colors):
    parts = []
    for label, center, dim in boxes(q):
        obj = trimesh.creation.box(extents=dim).apply_translation(center)
        obj.visual.vertex_colors = colors[label]
        parts.append(obj)
    for i, rail in enumerate(links(q)):
        if i == 1:
            obj = trimesh.creation.cylinder(
                radius=rail[2] / 2, segment=rail[:2], sections=16
            )
        else:
            obj = trimesh.convex.convex_hull(corners(rail))
        obj.visual.vertex_colors = colors["steel" if i == 0 else "lid"]
        parts.append(obj)
    return parts


def fit(cameras, refs, fixed, old, iterations=40):
    size = len(next(iter(refs.values())))
    matrices = np.array([cameras[r][1] for r in refs])
    target = np.array([im[:, :, 3] > 127 for im in refs.values()])
    start = np.uint8([fixed[r][:, :, 3] > 0.5 for r in refs])

    def loss(q):
        points = vertices(q)
        pv = matrices[:, :, :3] @ points.T + matrices[:, :, 3:]
        xy = (
            np.int32(
                np.rint(
                    (pv[:, :2] / pv[:, 3:] * np.array([0.5, -0.5])[None, :, None] + 0.5)
                    * size
                    * 16
                    - 8
                )
            )
            .transpose(0, 2, 1)
            .copy()
        )
        out = start.copy()
        for im, pts in zip(out, xy):
            for group in pts.reshape(-1, 8, 2):
                cv2.fillConvexPoly(im, cv2.convexHull(group), 1, shift=4)
        error = np.count_nonzero(out != target, axis=(1, 2))
        delta = (error - old) / old
        return delta.mean() + 2 * delta.max() + 2 * np.maximum(delta, 0).sum()

    bounds = [
        (-0.11, 0.015),
        (1.15, 1.45),
        (-1.16, -0.91),
        (-0.32, -0.12),
        (0.84, 0.985),
        (0.515, 0.54),
        (-0.075, -0.04),
        (0.65, 0.84),
        (-0.055, 0.12),
        (1.1, 1.29),
        (0.30, 0.47),
        (0.56, 0.91),
        (0.105, 0.21),
    ]
    return differential_evolution(
        loss, bounds, popsize=5, maxiter=iterations, seed=27, polish=False
    ).x


def refine(q, cam, refs, base, old, colors, silhouette_only=False):
    """Joint RGB and silhouette search on the same fixed cameras."""
    import moderngl
    from scipy.spatial import ConvexHull

    ctx = moderngl.create_standalone_context()
    prog = ctx.program(
        vertex_shader="""#version 330
    in vec3 xyz;in vec3 rgb;uniform mat4 camera;out vec3 c;
    void main(){gl_Position=camera*vec4(xyz,1.);c=rgb;}""",
        fragment_shader="""#version 330
    in vec3 c;out vec4 color;
    void main(){color=vec4(c,1.);}""",
    )
    size = len(next(iter(refs.values())))
    fb = ctx.simple_framebuffer((size, size), components=4)
    fb.use()
    ctx.enable(moderngl.DEPTH_TEST)
    xyz = vertices(q)
    n = len(xyz)
    faces = np.vstack(
        [ConvexHull(xyz[i : i + 8]).simplices + i for i in range(0, n, 8)]
    )
    rgb = np.repeat(
        np.array(
            [colors[a] for a, b, c in boxes(q)] + [colors["steel"], colors["lid"]]
        ),
        8,
        axis=0,
    )
    arr = np.vstack(
        [
            np.c_[xyz, rgb / 255],
            np.c_[base.vertices, base.visual.vertex_colors[:, :3] / 255],
        ]
    ).astype("f4")
    buf = ctx.buffer(arr.tobytes())
    ib = ctx.buffer(np.vstack([faces, base.faces + n]).astype("i4").tobytes())
    vao = ctx.simple_vertex_array(prog, buf, "xyz", "rgb", index_buffer=ib)
    mats = [np.float32(cam[r][1].T).tobytes() for r in refs]
    masks = np.array([a[::-1, :, 3] > 127 for a in refs.values()])
    region = np.array(
        [cv2.erode(np.uint8(a), np.ones((5, 5), "uint8")) for a in masks], bool
    )
    target = np.array([a[::-1, :, :3] for a in refs.values()])

    def loss(x):
        arr[:n, :3] = vertices(x)
        buf.write(arr[:n].tobytes())
        frames = []
        for m in mats:
            fb.clear()
            prog["camera"].write(m)
            vao.render()
            frames.append(
                np.frombuffer(fb.read(components=4), np.uint8).reshape(size, size, 4)
            )
        images = np.array(frames)
        silhouette = np.count_nonzero((images[:, :, :, 3] > 127) != masks, axis=(1, 2))
        if silhouette_only:
            delta = silhouette - old[:, 0]
            return delta.max() + 0.15 * delta.mean()
        err = np.abs(images[:, :, :, :3].astype("i2") - target)
        color = (err.sum(3) * region).sum((1, 2)) / (3 * region.sum((1, 2)))
        ratio = (np.column_stack([silhouette, color]) - old) / old
        return ratio.mean() + 2 * ratio.max() + 2 * np.maximum(ratio, 0).sum()

    lower = np.array(
        [
            -0.12,
            1.12,
            -1.16,
            -0.34,
            0.80,
            0.509,
            -0.085,
            0.65,
            -0.10,
            1.05,
            0.25,
            0.53,
            0.05,
        ]
    )
    upper = np.array(
        [
            0.02,
            1.48,
            -0.85,
            -0.1,
            1.02,
            0.545,
            -0.025,
            0.92,
            0.12,
            1.37,
            0.48,
            1.0,
            0.28,
        ]
    )
    try:
        best = loss(q)
        for step in (
            [0.007, 0.004, 0.002, 0.001]
            if silhouette_only
            else [0.055, 0.035, 0.02, 0.012, 0.007, 0.004, 0.002]
        ):
            for i in [4, 0, 1, 3, 2, 5, 9, 10, 11, 6, 7, 8, 12]:
                for sign in [1, -1]:
                    trial = q.copy()
                    trial[i] += sign * step
                    if not lower[i] <= trial[i] <= upper[i]:
                        continue
                    score = loss(trial)
                    if score < best:
                        q, best = trial, score
        return q
    finally:
        for resource in (vao, ib, buf, fb, prog, ctx):
            resource.release()


def paint(parts, cams, refs):
    """Bake each box end separately. Keep the lamp, post and grips off the cargo."""
    from PIL import Image
    from .component_depth import project

    size = len(refs["front"])
    atlas = np.zeros((size + 128, size * 2, 3), "uint8")
    for j, r in enumerate(("front", "back")):
        # Estimate one band per row, excluding the central steering column,
        # white outline, side bag and stickers, which are separate solids.
        pixels = refs[r][:, :, :3]
        yy, xx = np.indices((size, size))
        h, s, v = cv2.split(cv2.cvtColor(pixels, cv2.COLOR_RGB2HSV))
        allowed = (refs[r][:, :, 3] > 200) & (v < 245) & (s > 40) & (h < 125)
        allowed &= (
            ((h <= 35) | (h >= 90))
            & (np.abs(xx - size * 0.48) < size * 0.17)
            & (np.abs(xx - size * 0.48) > size * 0.07)
        )
        rows = np.flatnonzero(allowed.sum(1) > size * 0.11)
        if not len(rows):
            raise ValueError("Insufficient panel samples")

        bands = np.array([np.median(pixels[i][allowed[i]], axis=0) for i in rows])
        # Keep the lid free of the pale frame outline at the silhouette.
        bad = (bands[:, 2] > bands[:, 0]) & (bands[:, 2] > 125)
        bands[bad] = parts[2].visual.vertex_colors[0, :3]
        indices = np.argmin(np.abs(rows[:, None] - np.arange(size)), axis=0)
        atlas[:size, j * size : (j + 1) * size] = bands[indices, None, :]
    pieces = []
    coords = []
    for i, part in enumerate(parts):
        vertices = part.triangles.reshape(-1, 3)
        normal = np.repeat(part.face_normals, 3, axis=0)
        color = part.visual.vertex_colors[0, :3]
        atlas[size : size + 74, i * 32 : i * 32 + 32] = color
        uv = np.tile([i * 32 + 16, size + 64], (len(vertices), 1)).astype(float)
        if i in (0, 2, 7):
            for sign, r, j in [(1, "front", 0), (-1, "back", 1)]:
                keep = normal[:, 2] * sign > 0.99
                uv[keep] = project(vertices[keep], cams[r][1], size) + [size * j, 0]
        if i in (2, 7):
            start = parts[2].bounds[0, 2]
            span = parts[2].extents[2]
            edge = np.abs(normal[:, 0]) > 0.99
            atlas[size + 75 : size + 125, :size] = parts[2].visual.vertex_colors[0, :3]
            for t in (0.27, 0.76):
                atlas[
                    size + 75 : size + 125,
                    int(size * (t - 0.065)) : int(size * (t + 0.065)),
                ] = parts[7].visual.vertex_colors[0, :3]
            uv[edge, 0] = np.clip((vertices[edge, 2] - start) / span, 0.01, 0.99) * size
            uv[edge, 1] = size + 96
        uv /= np.array([2 * size, size + 128])
        uv[:, 1] = 1 - uv[:, 1]
        pieces.append(vertices)
        coords.append(uv)
    v = np.vstack(pieces)
    mesh = trimesh.Trimesh(v, np.arange(len(v)).reshape(-1, 3), process=False)
    mesh.visual = trimesh.visual.TextureVisuals(
        uv=np.vstack(coords),
        material=trimesh.visual.material.PBRMaterial(
            baseColorTexture=Image.fromarray(atlas), metallicFactor=0, roughnessFactor=1
        ),
    )
    return mesh
