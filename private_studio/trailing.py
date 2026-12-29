"""Trial for a dangling rear strand cut by the neck plane."""

import numpy as np
from app.rigid_parts import partition


def rejoin(mesh, plan):
    body, moving, origin = partition(mesh, plan)
    head, pivot, axis, angle = moving["Head"]
    pieces = sorted(body.decompose(), key=lambda p: p.volume(), reverse=True)
    if len(pieces) != 2:
        raise ValueError("Expected exactly one detached tip")
    torso, tip = pieces
    bounds = np.array(tip.bounding_box()).reshape(2, 3)
    h = mesh.extents[1]
    if (
        tip.volume() <= 0
        or tip.volume() > 0.12 * head.volume()
        or abs(bounds[1, 1] - plan["level"]) > 1e-5 * h
        or bounds[0, 1] < plan["level"] - 0.15 * h
        or bounds[1, 2] >= plan["neck_z"] - 0.025 * h
        or np.max(abs(bounds[:, 0] - plan["center_x"])) > 0.12 * h
    ):
        raise ValueError("Unexpected neck fragment")
    joined = head + tip
    if (
        len(joined.decompose()) != 1
        or abs(joined.volume() - head.volume() - tip.volume()) > 1e-6 * head.volume()
    ):
        raise ValueError("Tip is not continuous with head")
    pivot = [plan["center_x"], plan["level"], plan["neck_z"]]
    return torso, {"Head": (joined, pivot, axis, angle)}, origin
