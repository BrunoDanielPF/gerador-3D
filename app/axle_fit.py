"""Fit a shared ground plane and three tire envelopes to the entire camera orbit."""

import numpy as np
from scipy.optimize import differential_evolution
import cv2


def geometry(params, heights, base):
    x, spread, zf, zr, rf, rr, wf, wr, ground, bar, stem, thickness = params
    front = np.array([x, ground + rf, zf])
    left = np.array([x - spread, ground + rr, zr])
    right = np.array([x + spread, ground + rr, zr])
    moving = [(front, rf, wf), (left, rr, wr), (right, rr, wr)]
    fork = base * 0.015
    # Closed box beams, kept outside the swept tire except at its pivot.
    rails = []

    def add(a, b, w, h):
        rails.append((np.array(a), np.array(b), w, h))

    add(
        [x - spread + wr * 0.5, bar, zr],
        [x + spread - wr * 0.5, bar, zr],
        base * 0.09,
        thickness,
    )
    add([x, bar, zr], [x, stem, zf - rf * 0.65], base * 0.095, thickness)
    add(
        [x, stem, zf - rf * 0.65],
        [x, heights[0] + fork, zf - rf * 0.5],
        base * 0.075,
        thickness,
    )
    for side in (-1, 1):
        xf = x + side * (wf * 0.5 + fork * 0.6)
        add(
            [xf, front[1], zf], [xf, heights[0] + fork, zf - rf * 0.5], fork, fork * 1.4
        )
        xr = x + side * (spread - wr * 0.5 - fork * 0.6)
        add([xr, left[1], zr], [xr, heights[1] + fork, zr], fork, 2 * fork)
    add(
        [x - spread + wr * 0.5 + fork * 0.1, ground + rr + fork * 0.55, zr],
        [x + spread - wr * 0.5 - fork * 0.1, ground + rr + fork * 0.55, zr],
        base * 0.022,
        base * 0.023,
    )
    return moving, rails


def corners(rail):
    a, b, w, h = rail
    d = b - a
    d = d / np.linalg.norm(d)
    v = np.cross(d, [0, 1, 0] if abs(d[1]) < 0.9 else [0, 0, 1])
    v *= w * 0.5 / np.linalg.norm(v)
    u = np.cross(d, v) * (h / w)
    return np.vstack([p + np.array([-v - u, -v + u, v + u, v - u]) for p in (a, b)])


def fit(wheels, heights, cams, shell, refs, old, ground, iterations=70):
    c = np.array([w.bounds.mean(0) for w in wheels])
    r = wheels[0].extents[1] / 2
    rear = c[1:].mean(0)
    span = (c[2, 0] - c[1, 0]) / 2
    gap = c[0, 2] - rear[2]
    rr = np.mean([w.extents[1] / 2 for w in wheels[1:]])
    matrices = np.array([cams[k][1] for k in refs])
    targets = np.array([v[:, :, 3] > 127 for v in refs.values()])
    start = np.uint8([shell[k][:, :, 3] > 0.5 for k in refs])
    size = len(start[0])
    t = np.arange(20) * np.pi / 10
    disk = np.vstack(
        [
            np.column_stack((np.full(len(t), s), np.sin(t), np.cos(t)))
            for s in (-0.5, 0.5)
        ]
    )
    disk = np.vstack((disk * [1, 0.86, 0.86], disk * [0.65, 1, 1]))

    def loss(params):
        if (
            params[8] + max(2 * params[4] - heights[0], 2 * params[5] - heights[1])
            > -0.003 * gap
        ):
            return 1e6
        moving, rails = geometry(params, heights, gap)
        xyz = np.vstack(
            [p + disk * [w, d, d] for p, d, w in moving]
            + [corners(rail) for rail in rails]
        )
        proj = matrices[:, :, :3] @ xyz.T + matrices[:, :, 3:]
        xy = (
            np.int32(
                np.rint(
                    (
                        proj[:, :2] / proj[:, 3:] * np.array([0.5, -0.5])[None, :, None]
                        + 0.5
                    )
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
            for group in (pts[:240].reshape(-1, 80, 2), pts[240:].reshape(-1, 8, 2)):
                for points in group:
                    cv2.fillConvexPoly(im, cv2.convexHull(points), 1, shift=4)
        delta = np.count_nonzero(out != targets, axis=(1, 2)) - old
        delta[0] += size**2 * 0.00068
        return delta.mean() + 4 * np.max(delta) + 4 * np.maximum(delta, 0).mean()

    bounds = [
        (rear[0] - 0.04 * gap, rear[0] + 0.04 * gap),
        (0.85 * span, 1.22 * span),
        (c[0, 2] - 0.10 * gap, c[0, 2] + 0.04 * gap),
        (rear[2] - 0.04 * gap, rear[2] + 0.14 * gap),
        (0.75 * r, (heights[0] - ground) * 0.495),
        (0.8 * rr, (heights[1] - ground) * 0.495),
        (0.32 * r, 0.75 * r),
        (0.42 * rr, 1.24 * rr),
        (ground - 0.032 * gap, ground + 0.015 * gap),
        (ground + gap * 0.16, heights[1]),
        (ground + gap * 0.23, heights[0]),
        (0.045 * gap, 0.115 * gap),
    ]
    result = differential_evolution(
        loss, bounds, seed=43, popsize=5, maxiter=iterations, polish=False
    )
    return result.x, result.fun


def refine(params, heights, gap, cams, fixed, refs, old):
    """Local camera-space fit using exact pixel centres for the wheel silhouettes."""
    import moderngl
    from scipy.spatial import ConvexHull

    ctx = moderngl.create_standalone_context()
    prog = ctx.program(
        vertex_shader="""#version 330
    uniform mat4 camera;
    in vec3 position;
    void main(){gl_Position=camera*vec4(position,1.0);}""",
        fragment_shader="""#version 330
    out float mask;
    void main(){mask=1.;}""",
    )
    size = len(next(iter(refs.values())))
    fb = ctx.simple_framebuffer((size, size), components=1)
    t = np.arange(48) * np.pi / 24
    disk = np.vstack(
        [
            np.column_stack((np.full(len(t), s), np.sin(t) * d, np.cos(t) * d))
            for s, d in [
                (-0.5, 0.86),
                (-0.45, 0.94),
                (-0.325, 1),
                (0.325, 1),
                (0.45, 0.94),
                (0.5, 0.86),
            ]
        ]
    )
    faces = ConvexHull(disk).simplices
    boxfaces = ConvexHull(
        corners(([0.0, 0.0, 0.0], np.array([1.0, 0.0, 0.0]), 1.0, 1.0))
    ).simplices
    triangles = np.vstack(
        [faces + i * len(disk) for i in range(3)]
        + [boxfaces + 3 * len(disk) + i * 8 for i in range(8)]
    )
    ibo = ctx.buffer(triangles.astype("i4").tobytes())
    buf = ctx.buffer(reserve=(3 * len(disk) + 64) * 12)
    vao = ctx.simple_vertex_array(prog, buf, "position", index_buffer=ibo)
    fb.use()
    targets = [v[:, :, 3] > 127 for v in refs.values()]
    body = [fixed[r][:, :, 3] > 0.5 for r in refs]
    matrices = [np.float32(cams[r][1].T).tobytes() for r in refs]

    def loss(q):
        if q[8] + max(2 * q[4] - heights[0], 2 * q[5] - heights[1]) > -0.003 * gap:
            return 1e6
        moving, rails = geometry(q, heights, gap)
        xyz = np.vstack(
            [p + disk * [w, d, d] for p, d, w in moving]
            + [corners(rail) for rail in rails]
        )
        buf.write(xyz.astype("f4").tobytes())
        scores = []
        for mat, ref, start in zip(matrices, targets, body):
            fb.clear()
            prog["camera"].write(mat)
            vao.render()
            img = np.frombuffer(fb.read(components=1), np.uint8).reshape(size, size)[
                ::-1
            ]
            scores.append(np.count_nonzero((start | (img > 0)) != ref))
        delta = np.array(scores) - old
        return delta.max() + 0.15 * delta.mean() + 2 * np.maximum(delta, 0).mean()

    try:
        q = params.copy()
        value = loss(q)
        for step in (0.006, 0.0025, 0.001):
            for i in [3, 2, 1, 0, 7, 6, 10, 11, 5, 4, 8, 9]:
                for sign in [1, -1]:
                    trial = q.copy()
                    trial[i] += sign * gap * step
                    score = loss(trial)
                    if score < value:
                        q, value = trial, score
        return q
    finally:
        vao.release()
        ibo.release()
        buf.release()
        fb.release()
        prog.release()
        ctx.release()
