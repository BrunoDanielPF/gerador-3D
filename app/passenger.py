"""Optional upper-body skin for a passenger above a verified four-wheel vehicle."""

import json
import numpy as np
from PIL import Image
import trimesh
from .rigid_parts import digest


def head_box(items, bounds):
    left, top, right, bottom = bounds
    scale = np.array([right - left, bottom - top])
    if scale.min() < 32:
        raise ValueError("empty reference")
    boxes = []
    for entry in items:
        if entry["label"] != "a head" or entry["score"] < 0.30:
            continue
        box = (np.array(entry["box"]).reshape(2, 2) - [left, top]) / scale
        (x, y), (u, v) = box
        if (
            -0.06 <= y < 0.18
            and 0.15 < v < 0.42
            and 0.13 < v - y < 0.4
            and 0.16 < u - x < 0.8
            and 0.2 < (x + u) / 2 < 0.8
        ):
            boxes.append((entry["score"], box))
    if not boxes:
        raise ValueError("missing upper head")
    return max(boxes, key=lambda item: item[0])[1]


def locate(folder, mesh):
    obs = json.loads((folder / "observations.json").read_text(encoding="utf8"))
    boxes = []
    for role in ("front", "left", "right"):
        path = folder / "references" / (role + ".png")
        if digest(path) != obs["sha256"].get(role):
            raise ValueError("reference changed")
        with Image.open(path) as image:
            bounds = (
                image.convert("RGBA")
                .resize((512, 512))
                .getchannel("A")
                .point(lambda x: 255 if x > 127 else 0)
                .getbbox()
            )
        if not bounds:
            raise ValueError("empty reference")
        boxes.append(head_box(obs["views"][role], bounds))
    return rig_from_boxes(mesh.bounds, np.array(boxes))


def rig_from_boxes(bounds, boxes):
    bottoms = boxes[:, 1, 1]
    centers = boxes.mean(axis=1)[:, 0]
    depths = np.array([1 - centers[1], centers[2]])
    if np.ptp(bottoms) > 0.065 or np.ptp(depths) > 0.11:
        raise ValueError("inconsistent passenger views")
    lo, hi = bounds
    size = hi - lo
    pivot = lo + size * np.array([centers[0], 1 - np.median(bottoms), depths.mean()])
    radii = (
        size[[0, 2]]
        * np.array([np.ptp(boxes[0, :, 0]), np.mean(np.ptp(boxes[1:, :, 0], axis=1))])
        * 0.5
    )
    return dict(
        kind="passenger",
        height=float(size[1]),
        radii=radii.tolist(),
        bones={
            "Passenger": dict(
                parent="Body", pivot=pivot.tolist(), axis=[0, 1, 0], degrees=5.0
            )
        },
    )


def weights(vertices, rig, names):
    local = vertices - np.asarray(rig["bones"]["Passenger"]["pivot"])

    def ramp(v):
        t = np.clip(v, 0, 1)
        return t * t * (3 - 2 * t)

    height = ramp((local[:, 1] / rig["height"] + 0.052) / 0.12)
    radius = np.linalg.norm(local[:, [0, 2]] / np.array(rig["radii"]), axis=1)
    amount = height * ramp((1.65 - radius) / 0.55)
    indices = np.tile([0, names.index("Passenger"), 0, 0], (len(vertices), 1))
    values = np.zeros_like(indices, dtype=float)
    values[:, 0] = 1 - amount
    values[:, 1] = amount
    # Collision generation uses the dominant joint in the first column.
    select = amount > 0.5
    indices[select, :2] = indices[select, :2][:, ::-1]
    values[select, :2] = values[select, :2][:, ::-1]
    return indices, values


def validate(path, rig):
    scene = trimesh.load(path, force="scene", process=False)
    mesh = scene.geometry[scene.graph["Body"][1]]
    xyz = mesh.vertices
    spec = rig["bones"]["Passenger"]
    indices, values = weights(xyz, rig, ["Body", "Passenger"])
    blend = (values * indices).sum(1)
    if (blend > 0.95).sum() < 20 or np.any(
        blend[xyz[:, 1] < mesh.bounds[0, 1] + mesh.extents[1] * 0.52]
    ):
        raise ValueError("insufficient head support")
    edges = mesh.edges_unique
    base = mesh.edges_unique_length
    peak = 0.0
    for angle in (-spec["degrees"], spec["degrees"]):
        rotation = trimesh.transformations.rotation_matrix(
            np.deg2rad(angle), spec["axis"], spec["pivot"]
        )
        pose = xyz + blend[:, None] * (trimesh.transform_points(xyz, rotation) - xyz)
        diff = np.abs(
            np.linalg.norm(pose[edges[:, 0]] - pose[edges[:, 1]], axis=1) - base
        )
        peak = max(peak, float(diff.max()))
        if (
            np.any(diff > base * 0.35 + rig["height"] * 1e-5)
            or peak > rig["height"] * 0.012
        ):
            raise ValueError("excessive neck strain")
    return dict(weighted_vertices=int((blend > 0).sum()), max_edge_delta=peak)
