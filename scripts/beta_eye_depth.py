"""Static research copies. Verify silhouette changes at fixed cameras and after GLB import."""

import sys
import json
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_faces import (
    BASE,
    HOME,
    ROOT,
    check,
    CASES,
    register,
    bake,
    load_paint_mesh,
    sha,
    ANGLES,
    local_scores,
    patches,
    guard,
)
from private_studio.face_match import adjust_depth, eye_depth, reframed
from private_studio.silhouette import align, metrics, geometry
import trimesh


def choose(changes):
    best = 0
    gain = 0.005
    for f, row in changes.items():
        diff = np.asarray(row)
        if diff.shape != (8,) or not np.isfinite(diff).all() or diff.min() < -0.002:
            continue
        if diff.mean() > gain:
            best, gain = f, diff.mean()
    return best


def final_gate(scores, regions):
    values = np.asarray(scores, dtype=float)
    if values.shape != (8, 2, 3) or not np.isfinite(values).all():
        return False
    if any(row is None for row in regions.values()):
        return False
    diff = values[:, 1] - values[:, 0]
    return bool(
        choose({1: diff[:, 0]})
        and (diff[:, 1:] <= [0.05, 0.006]).all()
        and (diff[:, 1:].mean(axis=0) <= [0, 0.001]).all()
        and guard(regions)
    )


def main(local=False):
    report = {}
    selected = {}
    check.BASE = BASE / ("local-depth" if local else "depth")
    check.VIEW = check.BASE / "godot"
    for key in CASES:
        folder = HOME / "jobs" / key
        records = json.loads((BASE / (key + ".json")).read_text())
        mesh = load_paint_mesh(folder / "model.glb")
        trans = {}
        views = align(mesh, folder, 512, transforms=trans)
        _, anchors = register(mesh, folder, records)
        fit = eye_depth(views, anchors)
        if fit is None:
            continue
        base = metrics(mesh, views)
        changes = {}
        trials = {}
        options = (
            [(w, f) for w in [0.22, 0.30, 0.42, 0.56] for f in [0.20, 0.35, 0.50, 0.65]]
            if local
            else [(None, f) for f in [0.35, 0.65, 1.0]]
        )
        for width, factor in options:
            label = f"{width}/{factor}" if local else factor
            trial = adjust_depth(
                mesh,
                views,
                anchors,
                records,
                trans["front"],
                factor,
                width_in_spans=width,
            )
            if trial is None:
                continue
            score = metrics(trial, reframed(mesh, trial, views) if local else views)
            changes[label] = [score[r]["iou"] - base[r]["iou"] for r in ANGLES]
            trials[label] = trial
        winner = choose(changes)
        report[key] = dict(depth=fit[0], changes=changes, winner=winner)
        if not winner:
            continue
        selected[key] = (records, anchors, trans)
        dest = check.BASE / key
        dest.mkdir(exist_ok=True, parents=True)
        trial = trials[winner]
        registered, _ = register(trial, folder, records)
        new, _ = bake(
            trial,
            folder,
            mesh.visual.material.baseColorTexture.width,
            registered=registered,
            front_priority=True,
        )
        new.export(dest / "model.glb")
        saved = trimesh.load(dest / "model.glb", force="mesh", process=False)
        if not geometry(saved).is_volume or len(saved.faces) != len(mesh.faces):
            raise ValueError("Invalid trial geometry")
        (dest / "model.json").write_text(
            json.dumps(dict(sha256=sha(dest / "model.glb")))
        )
    if selected:
        check.render(selected)
        scores = check.audit(selected, [(k, i) for k in selected for i in [0, 1, 2, 7]])
        for key, (records, anchors, trans) in selected.items():
            images = [
                check.read(p, key)
                for p in [HOME, HOME / "review", BASE / "owner" / "godot", check.VIEW]
            ]
            regions = {}
            for role in ("front", *anchors):
                tiles = [check.tile(im, list(ANGLES).index(role)) for im in images]
                for label, roi in patches(
                    HOME / "jobs" / key,
                    records,
                    role,
                    (anchors.get(role), trans[role]),
                    tiles[0],
                ):
                    regions[role + "-" + label] = (
                        local_scores([im[roi] for im in tiles]) if roi else None
                    )
            report[key].update(
                godot=scores[key],
                regions=regions,
                passed=final_gate(scores[key], regions),
            )
    filename = "local-eye-depth.json" if local else "eye-depth.json"
    (ROOT / "docs/experimentos" / filename).write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    main("--local" in sys.argv)
