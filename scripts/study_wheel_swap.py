from fit_whole_parts import run as prior, keys
from study_volumes_v2 import baseline, buffers, combine, metrics, targets, read_parts
from app.wheel_swap import assembly, trim, radial_colors, textured_solid, layout
from app.local_detail import guarded
import numpy as np
import trimesh
import json
import shutil
from app.wheel_swap import bridge
from app.volume_parts import solid
from app.wheel_motion import save, reopen
from app.axle_fit import fit, refine
from fit_local_detail import roles

run = prior.parent / "wheel-swap-v1"


def setup(k):
    folder = prior / k
    records = json.loads((folder / "pieces.json").read_text())
    wheels = layout(
        [
            trimesh.load(folder / item["file"], force="mesh", process=False)
            for item in records
            if item["label"] == "wheel"
        ]
    )
    obj, _, cams, _, _ = baseline(k)
    source = textured_solid(obj)
    from fit_whole_parts import load_masks, prior as previous

    with np.load(previous / k / "frames.npz") as z:
        palette = radial_colors(
            load_masks(k)["wheel"], {r: z["ref_" + r] for r in ["left", "right"]}
        )
    return obj, source, wheels, cams, palette


def control(k, body, cams, size):
    frames = buffers(body, cams, size)
    refs, _ = targets(k, cams, frames[0], size)
    extras = read_parts(prior / k / "result.glb", True)
    if extras:
        frames = combine(frames, buffers(trimesh.util.concatenate(extras), cams, size))
    return refs, frames, metrics(frames[0], refs)


def assess(path, cams, controls):
    shell, frame, wheels = reopen(path)
    static = textured_solid(shell)
    for m in frame.split(only_watertight=False):
        static += solid(m)
    if len(static.decompose()) != 1:
        return None
    if np.ptp([m.bounds[0, 1] for m in wheels]) > 1e-5:
        return None
    combined = trimesh.util.concatenate([frame, *wheels])
    scores = {}
    for size, (refs, base, old) in controls.items():
        result = combine(buffers(shell, cams, size), buffers(combined, cams, size))
        new = metrics(result[0], refs)
        if not guarded(old, new):
            return None
        scores[size] = dict(before=old.tolist(), after=new.tolist())
    # Test a full revolution at offsets not aligned to the facets.
    for part in wheels:
        pivot = part.bounds.mean(0)
        for angle in np.linspace(0, 2 * np.pi, 14)[:-1]:
            rot = trimesh.transformations.rotation_matrix(angle, [1, 0, 0], pivot)
            if (static ^ solid(part.copy().apply_transform(rot))).volume() > 1e-9:
                return None
    return scores


def study(k):
    dest = run / k
    dest.mkdir(exist_ok=True, parents=True)
    source_path = prior / k / "result.glb"
    path = dest / "result.glb"
    shutil.copyfile(source_path, path)
    info = dict(
        wheels=sum(
            i["label"] == "wheel"
            for i in json.loads((prior / k / "pieces.json").read_text())
        ),
        accepted=False,
    )
    if info["wheels"] == 3:
        try:
            body, source, wheels, cams, palette = setup(k)
        except ValueError as error:
            info["reason"] = str(error)
            (dest / "scores.json").write_text(json.dumps(info, indent=2))
            return
        controls = {s: control(k, body, cams, s) for s in (384, 640)}
        centers = [w.bounds.mean(0) for w in wheels]
        gap = centers[0][2] - np.mean(centers[1:], 0)[2]
        ground = body.bounds[0, 1]
        best = np.inf
        for factors in [[1.04, 1.12], [1.045, 1.14], [1.02, 1.10]]:
            h = ground + np.array([w.extents[1] for w in wheels[:2]]) * factors
            shell = trim(body, source, *centers[:2], h)
            for size, (refs, _, old) in controls.items():
                fixed = buffers(shell, cams, size)
                aligned = {r: refs[r] for r in roles}
                if size == 384:
                    params, _ = fit(
                        wheels, h, cams, fixed[0], aligned, old[:, 0], ground
                    )
                params = refine(params, h, gap, cams, fixed[0], aligned, old[:, 0])
            moving, axles = assembly(params, h, gap, palette)
            candidate = dest / ("trial-" + str(factors[0]) + ".glb")
            save(candidate, shell, axles + bridge(source, gap), moving)
            scores = assess(candidate, cams, controls)
            print(k, factors, "accepted" if scores else "veto", flush=True)
            if scores:
                error = np.array(scores[640]["after"])[:, 0].mean()
                if error < best:
                    best = error
                    shutil.copyfile(candidate, path)
                    info.update(
                        accepted=True,
                        scores=scores,
                        params=params.tolist(),
                        heights=h.tolist(),
                        roles=roles,
                    )
    if not info["accepted"]:
        assert source_path.read_bytes() == path.read_bytes()
    (dest / "scores.json").write_text(json.dumps(info, indent=2))
    print(k, info["wheels"], info["accepted"], flush=True)


if __name__ == "__main__":
    for key in keys:
        study(key)
