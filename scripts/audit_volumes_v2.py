"""Geometric contact via winding number, and intermediate synthetic views."""

import numpy as np
import json
import trimesh
from study_volumes_v2 import baseline, run, keys, buffers, combine, check_depth, metrics
from study_component_depth import targets
from app.volume_export import read_parts
from app.texturing import pose_matrix
from app.local_detail import guarded


def touches(part, parent):
    points = parent.vertices[
        ((parent.vertices > part.bounds[0]) & (parent.vertices < part.bounds[1])).all(1)
    ]
    # A nonzero winding number proves that a parent vertex lies inside the addition.
    for point in points:
        a, b, c = (part.triangles - point).transpose(1, 0, 2)
        x, y, z = [np.linalg.norm(q, axis=1) for q in (a, b, c)]

        def dot(i, j):
            return (i * j).sum(1)

        omega = 2 * np.arctan2(
            dot(a, np.cross(b, c)),
            x * y * z + dot(a, b) * z + dot(b, c) * x + dot(c, a) * y,
        )
        if abs(omega.sum()) > 3 * np.pi:
            return True
    return False


def audit(k):
    info = json.loads((run / k / "scores.json").read_text())
    if not info["owners"]:
        return
    obj, parts, cams, _, _ = baseline(k)
    additions = read_parts(run / k / "result.glb", obj.visual.kind == "texture")
    start = 0
    for name, parent in parts.items():
        parent.vertices = obj.vertices[start : start + len(parent.vertices)]
        start += len(parent.vertices)
    for owner, part in zip(info["owners"], additions, strict=True):
        assert touches(part, parts[owner]), (k, owner)
    print(k, len(additions), "contacts")
    if not info["depth_before"]:
        return
    rotation = trimesh.transformations.rotation_matrix(np.pi / 8, [0, 1, 0])[:3, :3]
    off = {}
    for r, (cam, _) in cams.items():
        target = np.array(cam["target"])
        pos = target + rotation @ (cam["position"] - target)
        off[r] = (
            {**cam, "position": pos.tolist()},
            pose_matrix(pos, target, (0, 1, 0), cam["fov"]),
        )
    base = buffers(obj, off, 384)
    refs, truth = targets(k, off, base[0], 384)
    result = combine(base, buffers(trimesh.util.concatenate(additions), off, 384))
    exact = buffers(truth, off, 384)[1]
    old, new = [metrics(x[0], refs) for x in (base, result)]
    d1, d2 = [check_depth(x[1], exact) for x in (base, result)]
    print(
        k,
        "intermediate",
        old.mean(0),
        new.mean(0),
        d1.mean(),
        d2.mean(),
        guarded(old, new),
        (d2 <= d1).all(),
    )
    print("depth differences", d2 - d1)
    assert guarded(old, new) and (d2 <= d1).all()


if __name__ == "__main__":
    for key in keys:
        audit(key)
