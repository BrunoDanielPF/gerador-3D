"""T-pose fallback when the normal part detector rejected motion."""

import json
import numpy as np
import trimesh
from PIL import Image
from app.rigid_parts import evidence, partition


def neck(mesh, views, front, *, trailing=False):
    heads = evidence(views, "head")
    if (
        "front" not in heads
        or not {"left", "right"}.intersection(heads)
        or len(heads) < 3
    ):
        return
    legs = [v for v in views["front"] if v["label"] == "leg" and v["score"] >= 0.3]
    if len(legs) < 2:
        return
    w, h, d = mesh.extents
    if h <= 0 or not (0.7 < w / h < 1.5 and d / h < 0.42):
        return
    mask = np.array(front.convert("RGBA").resize((512, 512)))[:, :, 3] > 127
    y, x = np.nonzero(mask)
    if not len(y) or np.ptp(y) < 32 or np.ptp(x) < 32:
        return
    centers = [(v["box"][0] + v["box"][2]) / 2 for v in legs]
    mid = (x.min() + x.max()) * 0.5
    if (
        not min(centers)
        < mid - 0.01 * np.ptp(x)
        < mid + 0.01 * np.ptp(x)
        < max(centers)
    ):
        return
    x0, _, x1, y1 = heads["front"]["box"]
    if abs((x0 + x1) / 2 - (x.max() + x.min()) / 2) > 0.12 * np.ptp(x):
        return
    expected = (y.max() - y1) / np.ptp(y)
    if not 0.69 < expected < 0.92:
        return
    low = mesh.bounds[0, 1]
    # Wide arms above a narrower torso, head above the shoulders.
    arms = mesh.section([0, 1, 0], [0, low + h * (expected - 0.065), 0])
    waist = mesh.section([0, 1, 0], [0, low + h * 0.57, 0])
    if (
        arms is None
        or waist is None
        or arms.extents[0] < w * 0.65
        or waist.extents[0] > w * 0.5
    ):
        return
    options = []
    for t in np.linspace(expected - 0.035, expected + 0.042, 22):
        level = low + t * h
        cross = mesh.section([0, 1, 0], [0, level, 0])
        if cross is None or not 0.025 * h < cross.extents[0] < 0.19 * h:
            continue
        if len(cross.discrete) != (2 if trailing else 1):
            continue
        upper = mesh.vertices[mesh.vertices[:, 1] > level]
        if len(upper) < 10 or np.ptp(upper[:, 0]) > 0.36 * h:
            continue
        if np.ptp(upper[:, 0]) < cross.extents[0] * 1.15:
            continue
        if trailing:
            rear, core = sorted(cross.discrete, key=lambda loop: loop[:, 2].mean())
            if rear[:, 2].max() >= core[:, 2].min() - 0.005 * h or np.ptp(
                rear[:, 0]
            ) >= np.ptp(core[:, 0]):
                continue
            center = (core.min(0) + core.max(0)) / 2
            options.append(
                (
                    np.linalg.norm(np.diff(core, axis=0), axis=1).sum(),
                    level,
                    center[0],
                    center[2],
                )
            )
        else:
            options.append((cross.length, level, cross.bounds.mean(0)[0]))
    if not options:
        return
    if trailing:
        _, level, x, z = min(options)
        return dict(kind="head", level=float(level), center_x=float(x), neck_z=float(z))
    _, level, center = min(options)
    return dict(kind="head", level=float(level), center_x=float(center))


def detect(folder):
    views = json.loads((folder / "observations.json").read_text())["views"]
    mesh = trimesh.load(folder / "model.glb", force="mesh", process=False)
    with Image.open(folder / "references/front.png") as image:
        plan = neck(mesh, views, image)
    if plan is None:
        return None
    _, parts, _ = partition(mesh, plan)
    plan["pivots"] = {n: list(map(float, p)) for n, (_, p, _, _) in parts.items()}
    return plan
