"""Evaluate incremental closed volumes against the frozen depth controls."""

from study_component_depth import (
    data,
    targets,
    run as previous,
    keys,
    fresh,
    cases,
    render,
    metrics,
    joined,
)
from app.residual_volume import carve, overlaps
from app.texturing import SurfaceRenderer
from app.local_detail import guarded
import numpy as np
import trimesh
import sys
import json
import shutil
from app.volume_export import append_parts, read_parts

run = previous.parent / "volume-parts-verified"


def baseline(k):
    _, parts, cams, _ = data(k)
    path = previous / k / "result.glb"
    scene = trimesh.load(path, force="scene", process=False)
    if k in cases and k != "chest":
        obj = joined(scene.geometry)
    else:
        obj = trimesh.load(path, force="mesh", process=False)
    if k not in fresh:
        parts = scene.geometry
    labels = np.repeat(
        np.arange(1, len(parts) + 1), [len(m.vertices) for m in parts.values()]
    )
    assert len(labels) == len(obj.vertices)
    return obj, parts, cams, path, labels


def buffers(obj, cams, size):
    rr = SurfaceRenderer(obj)
    frames, depth = {}, {}
    try:
        for r, (cam, m) in cams.items():
            frames[r] = rr.render(m, size)
            p = rr.render(m, size, positions=True)
            depth[r] = np.where(
                p[:, :, 3] > 0.5,
                np.linalg.norm(p[:, :, :3] - cam["position"], axis=2),
                np.inf,
            )
    finally:
        rr.close()
    return frames, depth


def combine(base, extra):
    x, a = base
    y, b = extra
    return (
        {r: np.where((b[r] < a[r])[:, :, None], y[r], x[r]) for r in x},
        {r: np.minimum(a[r], b[r]) for r in x},
    )


def label_maps(obj, labels, cams, size):
    proxy = trimesh.Trimesh(obj.vertices, obj.faces, process=False)
    proxy.visual.vertex_colors = np.uint8(np.tile(labels[:, None], (1, 3)))
    return {
        r: np.rint(f[:, :, 0] * 255).astype(int)
        for r, f in render(proxy, cams, size).items()
    }


def check_depth(depth, truth):
    return np.array(
        [
            np.abs(d[mask] - truth[r][mask]).mean()
            for r, d in depth.items()
            if (mask := np.isfinite(d) & np.isfinite(truth[r])).any()
        ]
    )


def study(k):
    obj, parts, cams, path, labels = baseline(k)
    dest = run / k
    dest.mkdir(exist_ok=True, parents=True)
    sizes = (384, 640)
    base = {s: buffers(obj, cams, s) for s in sizes}
    refs = {}
    for s in sizes:
        refs[s], truth = targets(k, cams, base[s][0], s)
    initial = {s: metrics(base[s][0], refs[s]) for s in sizes}
    exact = buffers(truth, cams, 384)[1] if truth is not None else None
    before = check_depth(base[384][1], exact) if exact else None
    ids = label_maps(obj, labels, cams, 384)
    candidates = []
    for resolution in (104, 144):
        candidates.extend(
            carve(obj, list(parts), labels, cams, refs[384], ids, resolution)
        )
    print(k, "islands", [(n, c, v) for n, p, c, v in candidates], flush=True)
    selected = []
    current = base
    best = initial
    for owner, part, count, views in sorted(candidates, key=lambda p: -p[2]):
        if any(overlaps(part, existing) for _, existing in selected):
            continue
        trial = {}
        scores = {}
        for s in sizes:
            trial[s] = combine(current[s], buffers(part, cams, s))
            scores[s] = metrics(trial[s][0], refs[s])
            if not guarded(best[s], scores[s]):
                break
            if s == 384 and exact and (check_depth(trial[s][1], exact) > before).any():
                break
        else:
            current = trial
            best = scores
            selected.append((owner, part))
    print(
        k,
        "accepted",
        [n for n, p in selected],
        initial[640].mean(0),
        best[640].mean(0),
        flush=True,
    )
    destfile = dest / "result.glb"
    textured = obj.visual.kind == "texture"
    if selected:
        append_parts(path, destfile, selected, textured)
        recovered = read_parts(destfile, textured)
        assert len(recovered) == len(selected)
        extra = trimesh.util.concatenate(recovered)
        for s in sizes:
            current[s] = combine(base[s], buffers(extra, cams, s))
            best[s] = metrics(current[s][0], refs[s])
            assert guarded(initial[s], best[s]), (k, s, best[s] - initial[s])
        if exact:
            assert (check_depth(current[384][1], exact) <= before).all()
    else:
        shutil.copyfile(path, destfile)
        assert path.read_bytes() == destfile.read_bytes()
    result = dict(
        owners=[n for n, p in selected],
        candidates=len(candidates),
        triangles=sum(len(m.faces) for n, m in selected),
        before=initial[640].tolist(),
        after=best[640].tolist(),
        depth_before=before.tolist() if exact else None,
        depth_after=check_depth(current[384][1], exact).tolist() if exact else None,
    )
    (dest / "scores.json").write_text(json.dumps(result, indent=2))
    np.savez_compressed(
        dest / "frames.npz",
        **{
            f"{name}_{r}": a
            for name, batch in [
                ("ref", refs[640]),
                ("old", base[640][0]),
                ("new", current[640][0]),
            ]
            for r, a in batch.items()
        },
    )
    return selected


if __name__ == "__main__":
    for k in sys.argv[1:] or keys:
        study(k)
