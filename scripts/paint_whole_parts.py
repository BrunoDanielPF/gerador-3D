"""Repaint existing atlas texels only under compatible multiview masks."""

from fit_whole_parts import run, prior, keys, load_masks
from study_volumes_v2 import (
    baseline,
    combine,
    buffers,
    metrics,
    targets,
    read_parts,
    SurfaceRenderer,
)
from app.whole_components import fuse_atlas
import pygltflib as gl
import numpy as np
from PIL import Image
from io import BytesIO
import json
import sys
import shutil
import trimesh
import cv2


def patch_image(source, dest, image):
    doc = gl.GLTF2.load(str(source))
    assert len(doc.images) == 1
    payload = BytesIO()
    image.save(payload, format="PNG")
    blob = bytearray(doc.binary_blob())
    blob.extend(bytes(-len(blob) % 4))
    doc.bufferViews.append(
        gl.BufferView(buffer=0, byteOffset=len(blob), byteLength=payload.tell())
    )
    blob.extend(payload.getvalue())
    doc.images[0].bufferView = len(doc.bufferViews) - 1
    doc.images[0].mimeType = "image/png"
    doc.buffers[0].byteLength = len(blob)
    doc.set_binary_blob(bytes(blob))
    doc.save_binary(str(dest))


def continuous(original, ids, rgb, coords):
    h, w = original.shape[:2]
    # Smooth a residual instead of overwriting isolated texels or printed details.
    delta = np.zeros((h * w, 4), np.float32)
    delta[ids, :3] = rgb - original.reshape(-1, 3)[ids]
    delta[ids, 3] = 1
    smooth = cv2.GaussianBlur(delta.reshape(h, w, 4), (0, 0), 5)
    footprint = np.zeros((h, w), np.uint8)
    x, y = np.floor(np.vstack(coords) * [w, h]).astype(int).T
    footprint[h - 1 - y.clip(0, h - 1), x.clip(0, w - 1)] = 1
    footprint = cv2.dilate(footprint, np.ones((5, 5), np.uint8))
    alpha = cv2.GaussianBlur(footprint.astype("f4"), (0, 0), 2) * footprint
    weight = smooth[:, :, 3]
    alpha *= weight / (weight + 0.035)
    field = smooth[:, :, :3] / np.maximum(weight[:, :, None], 1e-6)
    # Preserve the existing paint in areas without a coherent colour bias.
    correction = field * alpha[:, :, None]
    correction *= np.clip((np.linalg.norm(correction, axis=2) - 12) / 22, 0, 1)[
        :, :, None
    ]
    correction = cv2.GaussianBlur(correction, (0, 0), 4)
    idx = np.flatnonzero(np.abs(correction).max(2) > 0.75)
    return idx, np.clip(
        original.reshape(-1, 3)[idx] + correction.reshape(-1, 3)[idx], 0, 255
    )


def noise(frames, refs):
    result = []
    for r, f in frames.items():
        valid = (
            cv2.erode(
                ((refs[r][:, :, 3] > 127) & (f[:, :, 3] > 0.5)).astype(np.uint8),
                np.ones((5, 5), np.uint8),
            )
            > 0
        )
        diff = f[:, :, :3] * 255 - refs[r][:, :, :3]
        detail = diff - cv2.GaussianBlur(diff, (5, 5), 1)
        result.append(float(np.abs(detail[valid]).mean()))
    return np.array(result)


def colors(mesh, cameras, refs, groups, base, original):
    renderer = SurfaceRenderer(mesh, uv_pass=True)
    try:
        uv = {
            r: renderer.render(m, 640, positions=True) for r, (_, m) in cameras.items()
        }
    finally:
        renderer.close()
    assigned = {}
    for label, views in groups.items():
        coords = []
        pixels = []
        for r, masks in views.items():
            mask = np.logical_or.reduce(masks).astype(np.uint8)
            area = cv2.erode(mask, np.ones((5, 5), np.uint8)) > 0
            area &= (uv[r][:, :, 3] > 0.5) & (refs[r][:, :, 3] > 127) & base[r]
            if not area.any():
                continue
            coords.append(uv[r][area, :2])
            pixels.append(refs[r][area, :3])
        ids, rgb = fuse_atlas(coords, pixels, original.shape)
        if len(ids):
            assigned[label] = continuous(original, ids, rgb, coords)
    if not assigned:
        return {}
    used = np.bincount(np.concatenate([ids for ids, rgb in assigned.values()]))
    return {
        name: (ids[used[ids] == 1], rgb[used[ids] == 1])
        for name, (ids, rgb) in assigned.items()
    }


def paint(k):
    folder = run / k
    source = prior / k / "result.glb"
    dest = folder / "result.glb"
    shutil.copyfile(source, dest)
    (folder / "paint.json").write_text(json.dumps(dict(selected=[])))
    obj, _, cams, _, _ = baseline(k)
    groups = load_masks(k)
    if obj.visual.kind != "texture" or not groups:
        return
    material = obj.visual.material
    original = np.array(material.baseColorTexture.convert("RGB"))
    arr = original.reshape(-1, 3)
    additions = read_parts(source, True)
    sizes = (640, 384)
    overlays = {}
    before = {}
    refs = {}
    visibility = {}
    for s in sizes:
        raw = buffers(obj, cams, s)
        refs[s], _ = targets(k, cams, raw[0], s)
        if additions:
            overlays[s] = buffers(trimesh.util.concatenate(additions), cams, s)
        if s == 640:
            visibility = {
                r: (d < overlays[s][1][r] if additions else np.isfinite(d))
                for r, d in raw[1].items()
            }
        if s == 640:
            original_noise = noise(
                combine(raw, overlays[s])[0] if additions else raw[0], refs[s]
            )
        before[s] = metrics(
            combine(raw, overlays[s])[0] if additions else raw[0], refs[s]
        )
    assignments = colors(obj, cams, refs[640], groups, visibility, original)
    if not assignments:
        return

    def evaluate(image):
        material.baseColorTexture = image
        out = {}
        for s in sizes:
            raw = buffers(obj, cams, s)
            final = combine(raw, overlays[s]) if additions else raw
            out[s] = metrics(final[0], refs[s])
            if s == 640:
                out["noise"] = noise(final[0], refs[s])
        return out

    def improves(a, b):
        return (b["noise"] <= original_noise + 0.002).all() and all(
            np.array_equal(a[s][:, 0], b[s][:, 0])
            and (b[s][:, 1] <= a[s][:, 1]).all()
            and b[s][:, 1].sum() < a[s][:, 1].sum()
            for s in sizes
        )

    best = before
    selected = []
    result = arr.copy()
    for label in sorted(assignments, key=lambda key: -len(assignments[key][0])):
        ids, rgb = assignments[label]
        if len(ids) < 100:
            continue
        for strength in (0.8, 0.35, 0.12):
            trial = result.copy()
            trial[ids] = np.rint((1 - strength) * arr[ids] + strength * rgb)
            score = evaluate(Image.fromarray(trial.reshape(original.shape)))
            if improves(best, score):
                result, best = trial, score
                selected.append([label, len(ids), strength])
                break
    # Ignore changes below a hundredth of one 8-bit channel unit on average.
    if selected and before[640][:, 1].mean() - best[640][:, 1].mean() < 0.01:
        best, selected = before, []
    if selected:
        patch_image(source, dest, Image.fromarray(result.reshape(original.shape)))
        image = next(
            iter(trimesh.load(dest, force="scene", process=False).geometry.values())
        ).visual.material.baseColorTexture
        best = evaluate(image)
        if not improves(before, best):
            shutil.copyfile(source, dest)
            selected = []
            best = before
    (folder / "paint.json").write_text(
        json.dumps(
            dict(
                selected=selected,
                noise_before=original_noise.tolist(),
                noise_after=best.get("noise", original_noise).tolist(),
                before=before[640].tolist(),
                after=best[640].tolist(),
            )
        )
    )
    print(k, selected, before[640].mean(0), best[640].mean(0), flush=True)


if __name__ == "__main__":
    for k in sys.argv[1:] or keys:
        paint(k)
