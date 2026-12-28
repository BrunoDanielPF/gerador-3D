"""Diagnostic correspondence study with frozen original GLBs and local renders."""

from pathlib import Path
import json
import sys
import cv2
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from private_studio.face_match import detector, candidates, front_landmarks, register
from private_studio.silhouette import bake
from app.asset_attributes import load_paint_mesh, replace_base_color_texture
from app.regional_projection import grid
from app.coherent_control import ANGLES
from scripts import check_silhouette as check
from scripts.beta_manifest import HOME, ROOT, sha

BASE = HOME.parent / "face-match"
ROLES = ("front", "front_left", "front_right", "left", "right")
CASES = (
    "cutemonsters__Bat",
    "cutemonsters__Bee",
    "animatedmen__Male_Shirt",
    "cutemonsters__Alien",
    "cutemonsters__Cactus",
    "cars__Cop",
    "farmanimal__Cow",
    "animatedmen__Male_Suit",
    "furniture__Chair",
    "farmanimal__Pig",
)


def detect(keys):
    import torch

    torch.set_num_threads(4)
    BASE.mkdir(exist_ok=True)
    locate = None
    for key in keys:
        folder = HOME / "jobs" / key
        path = BASE / (key + ".json")
        existing = json.loads(path.read_text()) if path.exists() else {}
        if all(r in existing for r in ROLES):
            continue
        locate = locate or detector()
        observations = json.loads((folder / "observations.json").read_text())
        for role in ROLES:
            heads = [
                a
                for a in observations["views"][role]
                if a["label"] == "a head" and a["score"] > 0.22
            ]
            head = max(heads, key=lambda a: a["score"])["box"] if heads else None
            existing[role] = locate(folder / "references" / (role + ".png"), head)
        path.write_text(json.dumps(existing))


def patches(folder, records, role, anchors, source):
    with Image.open(folder / "references" / (role + ".png")) as im:
        center, width = grid(np.array(im)[:, :, 3] > 127)
    origin, span = grid(source[:, :, 3] > 127)
    scale = span / width
    if role == "front":
        boxes = front_landmarks(candidates(records[role], (1, np.zeros(2))))
    else:
        # Map the confirmed detections back from the aligned 512 px canvas.
        _, projected = anchors
        boxes = [
            (k, (c - projected[1]) / projected[0], w / projected[0])
            for k, t, c, w in anchors[0]
        ]
    for index, (name, c, w) in enumerate(boxes):
        point = (c - center) * scale + origin
        radius = w * scale * 0.85
        x, y = np.maximum(np.floor(point - radius).astype(int), 0)
        u, v = np.minimum(np.ceil(point + radius).astype(int), len(source))
        roi = (slice(y, v), slice(x, u)) if min(u - x, v - y) >= 6 else None
        yield name + str(index), roi


def local_scores(crops):
    common = np.logical_and.reduce([im[:, :, 3] > 127 for im in crops])
    valid = cv2.erode(common.astype("uint8"), np.ones((3, 3), "uint8")) > 0
    if valid.sum() < 100:
        return None
    grays = [cv2.cvtColor(im, cv2.COLOR_RGBA2GRAY) for im in crops]

    def edge(gray):
        return (cv2.Canny(gray, 35, 75) > 0) & valid

    def misses(a, b):
        dist = cv2.distanceTransform((~b).astype("uint8"), cv2.DIST_L2, 5)
        return int((a & (dist > 3)).sum())

    edges = [edge(g) for g in grays]
    rows = []
    for i in range(1, len(crops)):
        delta = np.abs(crops[0][:, :, :3].astype(float) - crops[i][:, :, :3])
        count = edges[0].sum() + edges[i].sum()
        if count < 10:
            return None
        drift = (misses(edges[0], edges[i]) + misses(edges[i], edges[0])) / count
        rows.append([round(float(delta[valid].mean()), 4), round(float(drift), 5)])
    return rows


def guard(regions):
    expected = {"front-eye0", "front-eye1", "front_left-eye0", "front_right-eye0"}
    if not expected.issubset(regions):
        return False
    rows = np.asarray(list(regions.values()))
    if rows.ndim != 3 or rows.shape[1:] != (3, 2) or not np.isfinite(rows).all():
        return False
    # Require local non-regression against both the original and the unregistered projection.
    change = rows[:, 2:] - rows[:, :2]
    return bool((change <= [0.25, 0.006]).all() and (change.mean(axis=0) <= 0).all())


def main():
    from private_studio.silhouette import align

    detect(CASES)
    data = {}
    selected = {}
    for key in CASES:
        folder = HOME / "jobs" / key
        records = json.loads((BASE / (key + ".json")).read_text())
        mesh = load_paint_mesh(folder / "model.glb")
        views, anchors = register(mesh, folder, records)
        data[key] = {"matched": bool(anchors)}
        if not anchors:
            continue
        selected[key] = anchors
        data[key]["offset_px"] = {
            r: [[n, *np.round(c - t, 2).tolist()] for n, t, c, _ in items]
            for r, items in anchors.items()
        }
        for mode in ("plain", "owner"):
            dest = BASE / mode / key
            dest.mkdir(exist_ok=True, parents=True)
            trial, _ = bake(
                mesh,
                folder,
                mesh.visual.material.baseColorTexture.width,
                registered=views if mode == "owner" else None,
                front_priority=mode == "owner",
            )
            replace_base_color_texture(
                folder / "model.glb",
                dest / "model.glb",
                trial.visual.material.baseColorTexture,
            )
            (dest / "model.json").write_text(
                json.dumps(dict(sha256=sha(dest / "model.glb")))
            )
    if not selected:
        raise ValueError("No confirmed pairs")
    for mode in ("plain", "owner"):
        check.BASE = BASE / mode
        check.VIEW = check.BASE / "godot"
        check.render(selected)
        results = check.audit(selected, [(key, i) for key in selected for i in (0, 1)])
        for key in selected:
            data[key][mode] = results[key]
    for key, anchors in selected.items():
        folder = HOME / "jobs" / key
        transforms = {}
        align(load_paint_mesh(folder / "model.glb"), folder, 512, transforms=transforms)
        records = json.loads((BASE / (key + ".json")).read_text())
        images = [
            check.read(path, key)
            for path in (
                HOME,
                HOME / "review",
                BASE / "plain" / "godot",
                BASE / "owner" / "godot",
            )
        ]
        local = {}
        complete = True
        for role in ("front", *anchors.keys()):
            tiles = [check.tile(im, list(ANGLES).index(role)) for im in images]
            context = anchors.get(role), transforms[role]
            for label, roi in patches(folder, records, role, context, tiles[0]):
                if roi is None:
                    complete = False
                    continue
                rows = local_scores([im[roi] for im in tiles])
                if rows is None:
                    complete = False
                else:
                    local[role + "-" + label] = rows
        data[key].update(
            regions=local, coverage_complete=complete, passed=complete and guard(local)
        )
    (ROOT / "docs/experimentos/face-match.json").write_text(
        json.dumps(data, indent=2) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    main()
