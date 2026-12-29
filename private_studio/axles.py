"""Estimate shared axle centers from four disconnected tire cross sections."""

import numpy as np
from .tire import profile
from app.rigid_parts import partition


def sections(mesh, parameters):
    track, front, rear, y, radius, width = parameters
    floor = mesh.bounds[0, 1]
    rows = []
    for h in radius * np.linspace(0.23, 0.84, 9):
        cut = mesh.section([0, 1, 0], [0, floor + h, 0])
        if cut is None or len(cut.discrete) != 4:
            continue
        tires = {}
        for loop in cut.discrete:
            low, high = loop.min(0), loop.max(0)
            x, _, z = (low + high) / 2
            key = (int(x > 0), int(abs(z - front) < abs(z - rear)))
            if (
                key in tires
                or abs(abs(x) - track) > width * 0.5
                or abs(z - (front if key[1] else rear)) > 0.65 * radius
            ):
                break
            span = high - low
            if not (
                0.4 * width < span[0] < 1.6 * width
                and 0.5 * radius < span[2] < 2.5 * radius
            ):
                break
            tires[key] = [abs(x), z, (h * h + (0.5 * span[2]) ** 2) / (2 * h)]
        if len(tires) != 4:
            continue
        pairs = np.array([[tires[(side, axle)] for side in [0, 1]] for axle in [1, 0]])
        if np.ptp(pairs[:, :, 1], axis=1).max() > 0.15 * radius:
            continue
        rows.append(
            [pairs[:, :, 0].mean(), *pairs[:, :, 1].mean(1), np.median(pairs[:, :, 2])]
        )
    if len(rows) < 4:
        return
    fit = np.median(rows, axis=0)
    if (
        np.ptp(np.array(rows)[:, :3], axis=0).max() > 0.15 * radius
        or not 0.65 * radius < fit[3] < 1.25 * radius
    ):
        return
    return fit


def evaluate(mesh, params):
    plan = dict(kind="wheels", fit=dict(parameters=list(map(float, params))))
    body, parts, _ = partition(mesh, plan)
    plan["chassis_parts"] = len(body.decompose())
    plan["pivots"] = {k: list(map(float, v[1])) for k, v in parts.items()}
    metrics = {}
    for key, (piece, pivot, *_) in parts.items():
        vertices = piece.to_mesh().vert_properties[:, :3]
        metrics[key] = profile(vertices, np.array(pivot))
    return plan, metrics


def candidate(meshes, proposal):
    from copy import deepcopy

    if len(meshes) != 3 or proposal.get("kind") != "wheels":
        return None
    params = proposal["fit"]["parameters"]
    fit = sections(meshes[0], params)
    if fit is None:
        return None
    _, a, b, r = fit
    baseline = [evaluate(m, params)[1] for m in meshes]
    selected = None
    # The cut must clear the bottom of the tread even when it is not circular.
    for radius in r * np.array([1.0, 1.01, 1.02, 1.03, 1.04, 1.05, 1.07, 1.10]):
        for width in [params[-1], params[-1] * 1.12]:
            p = [params[0], a, b, r, radius, width]
            rows = []
            for m, old in zip(meshes, baseline, strict=True):
                try:
                    plan, metrics = evaluate(m, p)
                except ValueError:
                    break
                if plan["chassis_parts"] != 1 or any(
                    metrics[k]["runout"] >= old[k]["runout"]
                    or metrics[k]["gap"] > old[k]["gap"] + 0.001
                    for k in old
                ):
                    break
                rows.append(metrics)
            if len(rows) != 3:
                continue
            cost = max(v["runout"] for row in rows for v in row.values())
            if selected is None or cost < selected[0]:
                result = deepcopy(proposal)
                result["fit"]["parameters"] = plan["fit"]["parameters"]
                result["pivots"] = plan["pivots"]
                result.pop("dense_faces", None)
                result["cross_sections"] = True
                selected = cost, result, baseline, rows
    return selected
