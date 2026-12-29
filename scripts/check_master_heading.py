"""Audit a replay against the original Godot renders and actual exported clips."""

import sys
import json
import shutil
from pathlib import Path
import numpy as np
import pygltflib as gl
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_master_heading import OUT
from scripts.beta_manifest import HOME, ROOT, sha
from scripts.beta_wheel_review import godot, stage, frames, report, read_verified_export
from scripts.check_silhouette import read, tile, score
from private_studio.tire import NAMES, array, profile


def wheels(path):
    doc = gl.GLTF2.load(str(path))
    nodes = {node.name: node for node in doc.nodes}
    blob = doc.binary_blob()
    result = {}
    for name in sorted(NAMES):
        pivot = nodes["Bone" + name].translation
        attr = doc.meshes[nodes[name].mesh].primitives[0].attributes
        xyz = array(doc, blob, attr.POSITION, "<f4", 3)
        result[name] = dict(pivot=pivot, **profile(xyz, np.array(pivot)))
    return result


def audit(key):
    base = OUT / "audit" / key
    folders = dict(original=HOME / "jobs" / key, rotated=OUT / key)
    meta = {label: read_verified_export(folder) for label, folder in folders.items()}
    if sha(folders["original"] / "model.glb") != sha(
        HOME / "review/source" / (key + ".glb")
    ):
        raise ValueError("Original changed")
    (base / "source").mkdir(exist_ok=True, parents=True)
    shutil.copyfile(folders["rotated"] / "model.glb", base / "source/master.glb")
    (base / "sources.json").write_text(json.dumps([dict(id="master", unlit=True)]))
    godot(base, "render_beta.gd", [], False)
    atlases = [read(HOME, key), read(HOME / "review", key), read(base, "master")]
    scores = np.array([score([tile(frame, i) for frame in atlases]) for i in range(8)])
    result = dict(
        views=scores.round(6).tolist(),
        motion={k: v["motion"]["accepted"] for k, v in meta.items()},
    )
    print(scores.mean(0), result["motion"], flush=True)
    if all(result["motion"].values()):
        stage(base, folders)
        rows = frames(base, folders)
        report(base, rows)
        with Image.open(base / "comparison.gif") as gif:
            if gif.n_frames != 24:
                raise ValueError("Incomplete animation")
        for label, folder in folders.items():
            result[label] = []
            for i in range(3):
                poses = json.loads(
                    (base / label / "car" / f"poses-{i}.json").read_text()
                )
                if len(poses) != 33:
                    raise ValueError("Incomplete playback")
                result[label].append(
                    dict(poses=len(poses), wheels=wheels(folder / f"motion-{i}.glb"))
                )
    return result


if __name__ == "__main__":
    flagged = json.loads((ROOT / "docs/experimentos/heading.json").read_text())
    results = {
        k: audit(k)
        for k, v in flagged.items()
        if v["suspect"] and (OUT / k / "metadata.json").is_file()
    }
    if not results:
        raise ValueError("No replay")
    (ROOT / "docs/experimentos/master-heading.json").write_text(
        json.dumps(results, indent=2) + "\n"
    )
