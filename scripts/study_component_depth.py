from study_local_detail import (
    run as prior,
    novel,
    cases,
    character,
    load,
    joined,
    render,
    known_cameras,
    mesh,
    ROOT,
)
from fit_local_detail import metrics, patch
from app.component_depth import component_field, depth_maps, join_fields
from app.local_detail import protect, guarded
from app.region_shape import normal_agreement, cross_products
from app.regional_projection import grid
import numpy as np
import cv2
import json
import sys
import trimesh
import shutil
from PIL import Image

run = prior.parent / "component-depth-v1"
extra = {
    "radio": "3d9442b6-2ad1-4653-b51b-ef139cd5b38b",
    "tricycle": "44feb3e6-c569-4627-8a75-7f23a68e29a8",
    "robot": "e3a7decb-2526-479e-93f1-937e3db4870e",
}
fresh = ("owl", "seal")
keys = (*fresh, *extra, *cases, *novel)


def mascot(key, target):
    parts = {}

    def oval(label, center, radii, color):
        shape = trimesh.creation.icosphere(subdivisions=3)
        shape.vertices = shape.vertices * radii + center
        shape.visual.vertex_colors = [*color, 255]
        parts[label] = shape

    owl = key == "owl"
    fur = (91, 78, 134) if owl else (95, 153, 177)
    oval("torso", [0, -0.27, 0], [0.51, 0.58, 0.39], fur)
    oval("head", [0, 0.29, 0], [0.56, 0.43, 0.42], fur)
    oval("bib", [0, -0.35, 0.31], [0.32, 0.35, 0.09], (255, 219, 164))
    for sign in (-1, 1):
        s = str(sign)
        if owl:
            oval(
                "tuft" + s,
                [0.37 * sign, 0.57, -0.05],
                [0.13, 0.27 if target else 0.17, 0.12],
                (155, 103, 180),
            )
            oval(
                "rim" + s,
                [0.218 * sign, 0.34, 0.345],
                [0.202, 0.202, 0.082],
                (255, 239, 197),
            )
        oval(
            "eye" + s,
            [0.21 * sign, 0.35, 0.424 if owl else 0.37],
            [0.074, 0.084, 0.042],
            (32, 35, 57),
        )
        oval(
            "glint" + s,
            [0.21 * sign - 0.018, 0.38, 0.465 if owl else 0.41],
            [0.021, 0.021, 0.012],
            (255, 255, 255),
        )
        oval(
            "wing" + s,
            [0.46 * sign, -0.25, 0],
            [0.23 if target else 0.145, 0.35, 0.19],
            fur,
        )
        oval(
            "foot" + s,
            [0.24 * sign, -0.8, 0.07],
            [0.18, 0.095, 0.23],
            (236, 138, 45) if owl else fur,
        )
    if not owl:
        oval(
            "snout",
            [0, 0.18, 0.37],
            [0.28, 0.16, 0.2 if target else 0.12],
            (239, 220, 187),
        )
    oval(
        "nose",
        [0, 0.22, 0.43 if owl else (0.56 if target else 0.48)],
        [0.1, 0.12 if owl else 0.063, 0.13 if target else 0.08],
        (240, 137, 45) if owl else (33, 38, 62),
    )
    return parts


def register(k, obj, cams):
    from app.coherent_control import ANGLES

    order = sorted(cams, key=ANGLES.get)
    frames = render(obj, cams, 256)
    scores = []
    for sign in (1, -1):
        for phase in range(8):
            mapping = {r: order[(phase + sign * i) % 8] for i, r in enumerate(order)}
            trial = {r: frames[mapping[r]] for r in cams}
            # Refit each crop to its candidate frame before comparing orbits.
            metric = metrics(trial, targets(k, cams, trial, 256)[0]).mean(0)
            scores.append((metric[0] / 256**2 + metric[1] / 255, metric, mapping))
    best = min(scores, key=lambda a: a[0])
    if (best[1] <= scores[0][1]).all() and best[0] < scores[0][0] * 0.97:
        return {r: cams[best[2][r]] for r in cams}
    return cams


def data(k):
    if k in fresh:
        parts = mascot(k, False)
        obj = trimesh.util.concatenate(list(parts.values()))
        return obj, parts, known_cameras(obj), None
    if k in extra:
        folder = ROOT / "data/models" / extra[k]
        obj = mesh(folder)
        return obj, None, register(k, obj, known_cameras(obj)), folder / "model.glb"
    path = prior / k / "result.glb"
    _, _, cams = load(k)
    parts = trimesh.load(path, force="scene", process=False).geometry
    obj = (
        trimesh.util.concatenate(list(parts.values())) if k in novel else joined(parts)
    )
    return obj, parts, cams, path


def targets(k, cams, frames, size):
    if k in (*fresh, *novel):
        truth = (mascot if k in fresh else character)(k, True)
        actual = trimesh.util.concatenate(list(truth.values()))
        return {
            r: np.uint8(f.clip(0, 1) * 255)
            for r, f in render(actual, cams, size).items()
        }, actual
    from study_part_geometry import source

    folder = ROOT / "data/models" / extra[k] if k in extra else source(k)
    refs = {}
    for r, f in frames.items():
        c, w = grid(f[:, :, 3] > 0.5)
        with Image.open(folder / "references" / (r + ".png")) as im:
            src = np.array(im.convert("RGBA"))
        p, s = grid(src[:, :, 3] > 127)
        refs[r] = cv2.warpAffine(
            src, np.column_stack((np.eye(2) * w / s, c - p * w / s)), (size, size)
        )
    return refs, None


def groups(k, obj, parts):
    if k == "chest":
        return {}
    if k in extra:
        # Spatial patches when no semantic mesh partition exists.
        v = (obj.vertices - obj.bounds[0]) / obj.extents
        code = (v[:, 0] > 0.5).astype(int) + 2 * (v[:, 1] > 0.5)
        return {"patch" + str(i): np.flatnonzero(code == i) for i in range(4)}
    start = 0
    result = {}
    for name, p in parts.items():
        if name.lower() not in ("body", "head", "torso", "bib") and not name.startswith(
            ("eye", "glint", "rim", "foot")
        ):
            result[name] = np.arange(start, start + len(p.vertices))
        start += len(p.vertices)
    return result


def depth_error(obj, truth, cams):
    if truth is None:
        return None
    a = depth_maps(obj, cams, 384)
    b = depth_maps(truth, cams, 384)
    errors = []
    for r, (cam, _) in cams.items():
        keep = (a[r][:, :, 3] > 0.5) & (b[r][:, :, 3] > 0.5)

        def depth(m):
            return np.linalg.norm(m[r][keep, :3] - cam["position"], axis=1)

        errors.append(float(np.abs(depth(a) - depth(b)).mean()))
    return errors


def study(k):
    dest = run / k
    dest.mkdir(parents=True, exist_ok=True)
    obj, parts, cams, path = data(k)
    pos = np.array(obj.vertices)
    frames = render(obj, cams, 384)
    refs, truth = targets(k, cams, frames, 384)
    surfaces = depth_maps(obj, cams, 384)
    masks = {r: f[:, :, 3] > 127 for r, f in refs.items()}
    proposals = {}
    axial = {}
    rays = {}
    for name, ids in groups(k, obj, parts).items():
        local, counts = component_field(
            pos[ids], cams, surfaces, masks, obj.extents.max()
        )
        rays[name] = counts
        if not local.any():
            continue
        field = np.zeros_like(pos)
        field[ids] = local
        proposals[name] = join_fields(pos, [field])
        # Distill the network into one-axis stretches about the piece center.
        center = pos[ids].mean(0)
        offset = pos[ids] - center
        slopes = (offset * local).sum(0) / np.maximum((offset**2).sum(0), 1e-8)
        for axis, slope in enumerate(slopes):
            if abs(slope) < 0.01:
                continue
            group = name.rstrip("-0123456789") + "-axis" + str(axis)
            if group not in axial:
                axial[group] = np.zeros_like(pos)
            axial[group][ids, axis] = offset[:, axis] * np.clip(slope, -0.24, 0.38)
    if proposals:
        proposals = {"joint": sum(proposals.values()), **proposals}
    for name, field in axial.items():
        proposals[name] = join_fields(pos, [field])
    before_depth = depth_error(obj, truth, cams)
    before = metrics(frames, refs)
    validation = render(obj, cams, 640)
    check, _ = targets(k, cams, validation, 640)
    baseline = metrics(validation, check)
    best = baseline
    choice = "control"
    selected = pos
    selected_depth = before_depth
    normals = cross_products(pos, obj.faces)
    tried = 0
    for name, field in proposals.items():
        field = protect(pos, field, obj.faces)
        for scale in (1, 0.5, 0.25):
            trial = (pos + field * scale).astype("f4").astype(float)
            if normal_agreement(normals, trial, obj.faces) < 0.90:
                continue
            obj.vertices = trial
            score = metrics(render(obj, cams, 384), refs)
            tried += 1
            if not guarded(before, score):
                continue
            result = metrics(render(obj, cams, 640), check)
            if not guarded(baseline, result) or result[:, 0].sum() >= best[:, 0].sum():
                continue
            depth = depth_error(obj, truth, cams)
            if depth and np.any(np.array(depth) > before_depth):
                continue
            selected, best, choice, selected_depth = (
                trial,
                result,
                name + str(scale),
                depth,
            )
    obj.vertices = selected
    file = dest / "result.glb"
    if k in fresh:
        obj.export(file)
    elif choice == "control":
        shutil.copyfile(path, file)
    elif k in extra:
        obj.export(file)
    else:
        patch(k, parts, selected, file, path)
    report = dict(
        before=baseline.tolist(),
        after=best.tolist(),
        depth_before=before_depth,
        depth_after=selected_depth,
        counts=rays,
        choice=choice,
        tried=tried,
    )
    (dest / "scores.json").write_text(json.dumps(report, indent=2))
    print(
        k,
        choice,
        tried,
        baseline.mean(0).round(3),
        best.mean(0).round(3),
        [np.mean(d) for d in (before_depth, selected_depth) if d],
        flush=True,
    )


if __name__ == "__main__":
    for k in sys.argv[1:] or keys:
        study(k)
