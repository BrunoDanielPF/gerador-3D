"""Rebuild a separate painted and animated study from the closed volume controls."""

from study_volumes import output, run as controls, source, cases, mesh, meta
from app.part_finish import synchronize
from app.part_finish import segment, finish, unify, joined, relief, regional_color
from app.rig_skin import animate
from app.coherent_control import known_cameras
from app.texturing import SurfaceRenderer
from scipy.spatial import cKDTree
import numpy as np
import trimesh
from PIL import Image
import json
import sys
import shutil
import cv2

run = controls.parent / "parts-finish-v1"
size = 512


def views(obj, cameras, positions=False):
    renderer = SurfaceRenderer(obj)
    try:
        return {
            k: renderer.render(m, size, positions=positions)
            for k, (_, m) in cameras.items()
        }
    finally:
        renderer.close()


def masks(folder, parts, cameras, dest):
    labeled = []
    for index, (name, obj) in enumerate(parts.items(), 1):
        copy = trimesh.Trimesh(obj.vertices, obj.faces, process=False)
        copy.visual.vertex_colors = [index * 22, 0, 0, 255]
        labeled.append(copy)
    projected = views(trimesh.util.concatenate(labeled), cameras)
    result = {}
    for role, im in projected.items():
        with Image.open(folder / "references" / (role + ".png")) as image:
            ref = np.array(image.convert("RGBA"))
        labels, ref = segment(
            ref, np.rint(im[:, :, 0] * 255 / 22).astype("uint8"), im[:, :, 3] > 0.5
        )
        result[role] = (labels, ref, np.rint(im[:, :, 0] * 255 / 22).astype("uint8"))
        Image.fromarray(labels).save(dest / (role + ".png"))
    (dest / "labels.json").write_text(json.dumps(dict(enumerate(parts, 1))))
    return result


def compare(frames, reference, baseline):
    stats = {}
    for k, frame in frames.items():
        labels, ref, _ = reference[k]
        valid = labels > 0
        delta = abs(frame[:, :, :3] * 255 - ref[:, :, :3])
        stats[k] = [
            float(delta[valid].mean()),
            int(
                np.count_nonzero((frame[:, :, 3] > 0.5) ^ (baseline[k][:, :, 3] > 0.5))
            ),
            float(abs(frame[:, :, :3] - baseline[k][:, :, :3])[valid].mean() * 255),
        ]
    return stats


def save(parts, pivots, dest):
    scene = trimesh.Scene()
    rig = {}
    for name, obj in parts.items():
        piece = obj.copy()
        label = "Body" if name == "body" else name
        pivot = np.zeros(3) if label == "Body" else pivots[name]
        piece.apply_translation(-pivot)
        transform = trimesh.transformations.translation_matrix(pivot)
        scene.add_geometry(piece, node_name=label, geom_name=label, transform=transform)
        if label != "Body":
            sign = -1 if name.endswith("minus") else 1
            rig[label] = dict(
                pivot=pivot.tolist(),
                axis=[0, 0, 1] if "_" in name else [1, 0, 0],
                degrees=sign
                * (
                    3
                    if name.startswith("whiskers")
                    else 1.5 if name.startswith("ear") else 0.7
                ),
            )
    scene.export(dest / "static.glb")
    animate(dest / "static.glb", dest / "motion.glb", rig)
    return rig


def study(k, level):
    dest = run / (k + str(level))
    dest.mkdir(parents=True, exist_ok=True)
    folder = source(k)
    file = meta(folder)["lods"][level]["file"]
    control = controls / k / file
    original = output / k / file
    if control.read_bytes() == original.read_bytes():
        shutil.copyfile(original, dest / "static.glb")
        return dict(control=True)
    base = mesh(output / k, file)
    cameras = known_cameras(base)
    parts = trimesh.load(control, force="scene", process=False).geometry
    reference = masks(folder, parts, cameras, dest)
    tree = cKDTree(base.triangles_center)
    painted, pivots, info = {}, {}, {}
    for name, obj in parts.items():
        painted[name], pivots[name], info[name] = finish(base, obj, tree)
    synchronize(parts, painted, info)
    unify(painted, base.visual.material.baseColorTexture.height)
    baseline = views(base, cameras)
    before = compare(baseline, reference, baseline)
    frames = views(joined(painted), cameras)
    after = compare(frames, reference, baseline)
    whole = joined(painted)
    renderer = SurfaceRenderer(whole, uv_pass=True)
    samples = []
    try:
        for role, (_, matrix) in cameras.items():
            uv = renderer.render(matrix, size, positions=True)
            labels, ref, original_labels = reference[role]
            valid = (labels > 0) & (labels == original_labels) & (uv[:, :, 3] > 0.5)
            valid &= cv2.erode(labels, np.ones((3, 3), "uint8")) == cv2.dilate(
                labels, np.ones((3, 3), "uint8")
            )
            samples.append(
                (
                    uv[valid, :2],
                    labels[valid],
                    ref[valid, :3] - frames[role][valid, :3] * 255,
                )
            )
    finally:
        renderer.close()
    mat = whole.visual.material
    previous = mat.baseColorTexture
    mat.baseColorTexture = regional_color(
        previous, samples, base.visual.material.baseColorTexture.height
    )
    scores = compare(views(whole, cameras), reference, baseline)
    corrected = all(scores[r][0] <= before[r][0] for r in scores)
    if corrected:
        after = scores
    else:
        mat.baseColorTexture = previous
    trials = {}
    if any(n.startswith("whiskers") for n in painted):
        positions = views(base, {"front": cameras["front"]}, True)["front"]
        labels, ref, _ = reference["front"]
        for index, name in enumerate(parts, 1):
            if not name.startswith("whiskers"):
                continue
            for radius in (0.64, 0.30, 0.14):
                extra = relief(labels == index, ref, positions, radius)
                if extra is None:
                    continue
                obj = painted[name]
                # Use the darkest existing sample on this component.
                tex = np.asarray(obj.visual.material.baseColorTexture)[::-1]
                xy = (obj.visual.uv * np.array(tex.shape[:2][::-1])).astype(int)
                sample = tex[xy[:, 1] % len(tex), xy[:, 0] % tex.shape[1]].mean(1)
                uv = obj.visual.uv[sample.argmin()]
                extra.visual = trimesh.visual.TextureVisuals(
                    uv=np.tile(uv, (len(extra.vertices), 1)),
                    material=obj.visual.material,
                )
                trial = {**painted, name: joined({"a": obj, "b": extra})}
                check = compare(views(joined(trial), cameras), reference, baseline)
                accept = check["front"][0] < after["front"][0] and all(
                    check[r][0] <= after[r][0] and check[r][1] <= after[r][1]
                    for r in check
                )
                trials[name + str(radius)] = dict(
                    accepted=accept, faces=len(extra.faces), scores=check
                )
                if accept:
                    painted, after = trial, check
                    break
    if any(after[r][0] > before[r][0] for r in before):
        raise ValueError("Color regression")
    rig = save(painted, pivots, dest)
    return dict(
        before=before,
        after=after,
        parts=info,
        rig=rig,
        trials=trials,
        corrected=corrected,
    )


if __name__ == "__main__":
    for k in sys.argv[1:] or cases:
        for level in range(3):
            result = study(k, level)
            (run / (k + str(level)) / "report.json").write_text(
                json.dumps(result, indent=2)
            )
            print(
                k,
                level,
                [
                    np.mean(list(result[a].values()), axis=0).round(4).tolist()
                    for a in ("before", "after")
                    if a in result
                ],
                {n: t["accepted"] for n, t in result.get("trials", {}).items()},
                flush=True,
            )
