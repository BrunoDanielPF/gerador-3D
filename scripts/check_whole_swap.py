"""Try whole-node replacement only where the source already has detachable solids."""

from fit_whole_parts import run, prior
from study_volumes_v2 import baseline, buffers, targets, metrics, check_depth
from app.local_detail import guarded
from app.texturing import pose_matrix
import trimesh
import numpy as np
import json
import shutil


def orbit(cams):
    rotation = trimesh.transformations.rotation_matrix(np.pi / 8, [0, 1, 0])[:3, :3]
    off = {}
    for r, (cam, _) in cams.items():
        target = np.array(cam["target"])
        pos = target + rotation @ (cam["position"] - target)
        off[r] = (
            {**cam, "position": pos.tolist()},
            pose_matrix(pos, target, (0, 1, 0), cam["fov"]),
        )
    return off


def swap(k):
    obj, parts, cams, path, _ = baseline(k)
    dest = run / k
    pieces = json.loads((dest / "pieces.json").read_text())
    controls = []
    for views, size in [(cams, 384), (cams, 640), (orbit(cams), 384)]:
        frames, d = buffers(obj, views, size)
        refs, truth = targets(k, views, frames, size)
        exact = buffers(truth, views, size)[1]
        controls.append(
            (views, size, refs, metrics(frames, refs), exact, check_depth(d, exact))
        )

    def validate(mesh):
        scores = []
        for views, size, refs, old, exact, depth in controls:
            frames, d = buffers(mesh, views, size)
            after = metrics(frames, refs)
            if not guarded(old, after) or (check_depth(d, exact) > depth).any():
                return None
            scores.append([old.tolist(), after.tolist()])
        return scores

    best = None
    selected = None
    for item in pieces:
        m = trimesh.load(dest / item["file"], force="mesh", process=False)
        names = [n for n in parts if n.rstrip("-0123456789") == item["label"]]
        if not names:
            continue
        name = min(names, key=lambda n: np.linalg.norm(m.centroid - parts[n].centroid))
        old = parts[name]
        for alpha in (1, 0.5, 0.25):
            part = m.copy()
            part.vertices = (
                (m.vertices - m.bounds.mean(0))
                * (alpha + (1 - alpha) * old.extents / m.extents)
                + alpha * m.bounds.mean(0)
                + (1 - alpha) * old.bounds.mean(0)
            )
            trial = {**parts, name: part}
            scores = validate(trimesh.util.concatenate(list(trial.values())))
            if scores and (
                not best
                or np.sum(np.array(scores[1][1])[:, 0])
                < np.sum(np.array(best["scores"][1][1])[:, 0])
            ):
                best = dict(name=name, alpha=alpha, scores=scores)
                selected = trial
    output = dest / "result.glb"
    if best:
        scene = trimesh.Scene()
        for name, m in selected.items():
            scene.add_geometry(m, node_name=name, geom_name=name)
        scene.export(output)
        assert validate(trimesh.load(output, force="mesh", process=False))
    else:
        shutil.copyfile(prior / k / "result.glb", output)
    (dest / "swap.json").write_text(json.dumps(best))
    print(k, best and best["name"], flush=True)


if __name__ == "__main__":
    for k in ("rabbit", "bear"):
        swap(k)
