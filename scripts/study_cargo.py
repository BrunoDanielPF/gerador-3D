from study_wheel_swap import (
    run as previous,
    keys,
    baseline,
    buffers,
    combine,
    reopen,
    targets,
    metrics,
    guarded,
    roles,
    solid,
)
from app.cargo_fit import fit, build, palette
import numpy as np
import trimesh
import json

from app.cargo_fit import refine, paint
from app.wheel_motion import save
from app.wheel_swap import textured_solid, radial_colors
from app.paired_axles import fit_pairs
from fit_whole_parts import load_masks, prior as source
from study_volumes_v2 import joined
import manifold3d as md
import shutil
import sys

run = previous.parent / "cargo-v1"


def control(k, size, cams):
    a, f, w = reopen(previous / k / "result.glb")
    b, _, _, _, _ = baseline(k)
    refs = targets(k, cams, buffers(b, cams, size)[0], size)[0]
    before = combine(
        buffers(a, cams, size), buffers(trimesh.util.concatenate([f, *w]), cams, size)
    )[0]
    return {r: refs[r] for r in roles}, before


def load(k):
    _, _, cams, _, _ = baseline(k)
    a, f, w = reopen(previous / k / "result.glb")
    fixed = [
        p
        for p in f.split(only_watertight=False)
        if p.bounds[0, 1] < a.bounds.mean(0)[1]
    ]
    return cams, fixed, w


def verify_rig(path):
    shell, chassis, wheels = reopen(path)
    meshes = list(
        trimesh.Trimesh(shell.vertices, shell.faces, process=True).split(
            only_watertight=False, repair=False
        )
    )
    meshes.extend(chassis.split(only_watertight=False, repair=False))
    merged = sum([solid(m) for m in meshes[1:]], solid(meshes[0]))
    if len(merged.decompose()) != 1:
        return False
    for part in wheels:
        for angle in np.linspace(0, 2 * np.pi, 14)[:-1]:
            rot = trimesh.transformations.rotation_matrix(
                angle, [1, 0, 0], part.bounds.mean(0)
            )
            if (merged ^ solid(part.copy().apply_transform(rot))).volume() > 1e-9:
                return False
    return True


def cargo(k, dest):
    cams, f, w = load(k)
    body = trimesh.util.concatenate(f + w)
    refs, old = control(k, 224, cams)
    colors = palette(refs)
    q = fit(cams, refs, buffers(body, cams, 224)[0], metrics(old, refs)[:, 0])
    for size in [224, 384, 512, 640]:
        refs, old = control(k, size, cams)
        q = refine(q, cams, refs, body, metrics(old, refs), colors, size == 640)
    shell = paint(build(q, colors), cams, refs)
    trial = dest / "candidate.glb"
    save(trial, shell, f, w)
    a, b, d = reopen(trial)
    ok = verify_rig(trial)
    report = {"upper": q.tolist(), "connected_and_clear": ok}
    for size in [384, 640]:
        refs, old = control(k, size, cams)
        new = combine(
            buffers(a, cams, size),
            buffers(trimesh.util.concatenate([b] + d), cams, size),
        )[0]
        x, y = metrics(old, refs), metrics(new, refs)
        report[str(size)] = dict(before=x.tolist(), after=y.tolist())
        ok = ok and guarded(x, y)
        print(k, size, x.mean(0), y.mean(0), ok, flush=True)
    if ok:
        shutil.copyfile(trial, dest / "result.glb")
    report["upper_accepted"] = bool(ok)
    return report


def pair_trial(k, dest):
    body, parts, cams, _, _ = baseline(k)
    masks = load_masks(k)["wheel"]
    with np.load(source / k / "frames.npz") as z:
        refs = {r: z["ref_" + r] for r in cams}
        old = {r: z["new_" + r] for r in cams}
    wheels, errors = fit_pairs(masks, cams, body.bounds, radial_colors(masks, refs))
    from app.paired_axles import hub_art

    hub_art(wheels, masks, refs)
    scene = trimesh.Scene()
    frame = textured_solid(parts["Body"])
    for name, wheel in zip(
        ["FrontLeft", "RearLeft", "FrontRight", "RearRight"], wheels
    ):
        center = wheel.bounds.mean(0)
        scene.add_geometry(
            wheel.copy().apply_translation(-center),
            node_name=name,
            geom_name=name,
            transform=trimesh.transformations.translation_matrix(center),
        )
        cutter = (
            md.Manifold.cylinder(
                wheel.extents[0] * 1.5,
                wheel.extents[1] * 0.53,
                circular_segments=48,
                center=True,
            )
            .rotate([0, 90, 0])
            .translate(tuple(center))
        )
        frame = frame - cutter
    scene.export(dest / "axles.glb")
    raw = frame.to_mesh64()
    uv = raw.vert_properties[:, 3:5].copy()
    uv[(uv == 0).all(1)] = parts["Body"].visual.uv[
        parts["Body"].vertices[:, 1].argmin()
    ]
    cut = trimesh.Trimesh(raw.vert_properties[:, :3], raw.tri_verts, process=False)
    cut.visual = trimesh.visual.TextureVisuals(uv=uv, material=body.visual.material)
    trial = joined({**parts, "Body": cut})
    new = combine(
        buffers(trial, cams, 640), buffers(trimesh.util.concatenate(wheels), cams, 640)
    )[0]
    x, y = metrics(old, refs), metrics(new, refs)
    print(
        k, len(wheels), errors.mean(), x.mean(0), y.mean(0), guarded(x, y), flush=True
    )
    return dict(
        pair_error=errors.tolist(),
        before=x.tolist(),
        after=y.tolist(),
        passes_image_gate=bool(guarded(x, y)),
        separate=True,
    )


def study(k):
    dest = run / k
    dest.mkdir(exist_ok=True, parents=True)
    shutil.copyfile(previous / k / "result.glb", dest / "result.glb")
    info = json.loads((previous / k / "scores.json").read_text())
    if info["accepted"]:
        info.update(cargo(k, dest))
    elif "wheel" in load_masks(k):
        try:
            info.update(pair_trial(k, dest))
        except ValueError as exc:
            info["skip"] = str(exc)
    else:
        from app.portrait_motion import articulate

        info["look"] = articulate(previous / k / "result.glb", dest / "result.glb")
    (dest / "scores.json").write_text(json.dumps(info, indent=2))


if __name__ == "__main__":
    for k in sys.argv[1:] or keys:
        study(k)
