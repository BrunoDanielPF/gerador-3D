"""Export every candidate that survived the predeclared silhouette limits."""

import json
import shutil
import sys
from pathlib import Path
import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_eye_depth import (
    BASE,
    ROOT,
    HOME,
    ANGLES,
    choose,
    adjust_depth,
    check,
    load_paint_mesh,
    register,
    align,
    bake,
    geometry,
    patches,
    local_scores,
    final_gate,
)
from scripts.beta_wheel_review import godot


def main(keep_uv=False):
    scores = json.loads((ROOT / "docs/experimentos/local-eye-depth.json").read_text())
    output = BASE / ("retry-frozen" if keep_uv else "retry")
    source = output / "source"
    source.mkdir(parents=True, exist_ok=True)
    items = []
    contexts = {}
    for key, case in scores.items():
        if not case["winner"]:
            continue
        folder = HOME / "jobs" / key
        records = json.loads((BASE / (key + ".json")).read_text())
        mesh = load_paint_mesh(folder / "model.glb")
        trans = {}
        align(mesh, folder, 512, transforms=trans)
        views, anchors = register(mesh, folder, records)
        contexts[key] = (records, trans, anchors)
        for label, changes in case["changes"].items():
            if not choose({1: changes}):
                continue
            width, factor = map(float, label.split("/"))
            name = key + "__" + str(len(items))
            path = source / (name + ".glb")
            trial = adjust_depth(
                mesh,
                views,
                anchors,
                records,
                trans["front"],
                factor,
                width_in_spans=width,
            )
            if keep_uv:
                new = load_paint_mesh(BASE / "owner" / key / "model.glb")
                if not np.array_equal(
                    mesh.vertices, new.vertices
                ) or not np.array_equal(mesh.faces, new.faces):
                    raise ValueError("Mismatched input topology")
                new.vertices = trial.vertices.copy()
            else:
                registered, _ = register(trial, folder, records)
                new, _ = bake(
                    trial,
                    folder,
                    mesh.visual.material.baseColorTexture.width,
                    registered=registered,
                    front_priority=True,
                )
            new.export(path)
            saved = trimesh.load(path, force="mesh", process=False)
            if not geometry(saved).is_volume or len(saved.faces) != len(mesh.faces):
                raise ValueError(name)
            items.append(dict(id=name, unlit=True, key=key, variant=label))
            print(name, label, flush=True)
    (output / "sources.json").write_text(json.dumps(items))
    godot(output, "render_beta.gd", [], False)
    results = {}
    for key, (records, trans, anchors) in contexts.items():
        images = [
            check.read(p, key)
            for p in [HOME, HOME / "review", BASE / "owner" / "godot"]
        ]
        trials = {}
        for item in items:
            if item["key"] != key:
                continue
            candidate = check.read(output, item["id"])
            full = []
            regions = {}
            for i, role in enumerate(ANGLES):
                tiles = [check.tile(im, i) for im in [*images, candidate]]
                full.append(check.score([tiles[0], tiles[1], tiles[3]]))
                if role != "front" and role not in anchors:
                    continue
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
            passed = final_gate(full, regions)
            change = np.array(full)[:, 1] - np.array(full)[:, 0]
            trials[item["variant"]] = dict(
                views=np.asarray(full).round(6).tolist(),
                approved=passed,
                mean=change.mean(0).round(6).tolist(),
                worst=[
                    round(float(change[:, 0].min()), 6),
                    *change[:, 1:].max(0).round(6).tolist(),
                ],
                regions=regions,
            )
        eligible = [k for k, v in trials.items() if v["approved"]]
        results[key] = dict(
            selected=max(eligible, key=lambda k: trials[k]["mean"][0], default=None),
            trials=trials,
        )
    selected = []
    for item in items:
        key = item["key"]
        if item["variant"] != results[key]["selected"]:
            continue
        selected.append(key)
        shutil.copyfile(
            output / "renders" / (item["id"] + ".png"),
            output / "renders" / (key + ".png"),
        )
    if selected:
        check.BASE = check.VIEW = output
        check.audit(selected, [(key, i) for key in selected for i in [0, 1, 2, 7]])
    filename = "depth-frozen.json" if keep_uv else "depth-retry.json"
    (ROOT / "docs/experimentos" / filename).write_text(
        json.dumps(results, indent=2) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    main("--keep-uv" in sys.argv)
