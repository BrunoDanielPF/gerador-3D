"""Render static copies with independent scale correction and unchanged UVs."""

import json
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_boundary_fit import (
    HOME,
    ROOT,
    PRIOR,
    KEYS,
    read,
    views,
    godot,
    input_brightness,
    measure,
)
from private_studio.aspect_fit import axes
from private_studio.chassis_fit import ratios
from private_studio.tire import gl, array
from private_studio.paint_package import image_and_buffer
from app.asset_attributes import load_paint_mesh

REPAINT = "--repaint" in sys.argv
RUN = "aspect-repaint" if REPAINT else "aspect-fit"
OUT = HOME.parent / RUN


def export(src, dest, job):
    mesh = load_paint_mesh(src)
    scale = axes(mesh.vertices, ratios(job))
    doc = gl.GLTF2.load(str(src))
    (obj,) = doc.meshes
    (prim,) = obj.primitives
    attr = prim.attributes
    if doc.skins or doc.animations or attr.TANGENT is not None:
        raise ValueError("Static without tangents required")
    raw = bytearray(doc.binary_blob())
    xyz = array(doc, raw, attr.POSITION, "<f4", 3)
    if not np.array_equal(xyz, mesh.vertices):
        raise ValueError("Unexpected transform")
    center = mesh.bounds.mean(0)
    center[1] = mesh.bounds[0, 1]
    xyz[:] = (mesh.vertices - center) * scale + center
    acc = doc.accessors[attr.POSITION]
    acc.min, acc.max = xyz.min(0).tolist(), xyz.max(0).tolist()
    normals = array(doc, raw, attr.NORMAL, "<f4", 3)
    normals[:] /= scale
    normals[:] /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-8)
    doc.set_binary_blob(bytes(raw))
    doc.save_binary(str(dest))
    check = load_paint_mesh(dest)
    if not (
        np.array_equal(check.vertices, xyz)
        and np.array_equal(check.faces, mesh.faces)
        and np.array_equal(check.visual.uv, mesh.visual.uv)
        and np.array_equal(image_and_buffer(src)[0], image_and_buffer(dest)[0])
    ):
        raise ValueError("Invalid GLB")
    return scale.tolist()


def repaint(source, dest, job):
    from private_studio.diagonal_fill import project, parallel_cameras
    from private_studio.paint_package import update

    mesh = load_paint_mesh(source)
    with Image.open(job / "diagnostics/model-conflicts.png") as im:
        variants, stats = project(
            mesh,
            parallel_cameras(mesh, job),
            np.asarray(im.convert("RGB")),
            spread=True,
        )
    if stats["unlinked"]:
        raise ValueError("Disconnected paint")
    update(
        source.parent,
        dest.parent,
        source.name,
        np.asarray(mesh.visual.material.baseColorTexture.convert("RGB")),
        variants["spread"],
    )


def prepare():
    src = OUT / "source"
    src.mkdir(exist_ok=True, parents=True)
    scales = {}
    for key in KEYS:
        scales[key] = export(
            PRIOR / "source" / (key + "-spread.glb"),
            src / (key + ".glb"),
            HOME / "jobs" / key,
        )
        if REPAINT:
            stage = OUT / key
            stage.mkdir(exist_ok=True)
            static = src / (key + ".glb")
            static.replace(stage / static.name)
            repaint(stage / static.name, static, HOME / "jobs" / key)
        print(key, scales[key], flush=True)
    (OUT / "sources.json").write_text(
        json.dumps([dict(id=k, unlit=True) for k in KEYS])
    )
    (OUT / "scales.json").write_text(json.dumps(scales))
    godot(OUT, "render_beta.gd", [], False)


def scores(ref, a, b):
    target, old, new = [frame[:, :, 3] > 127 for frame in (ref, a, b)]
    common = np.minimum(a[:, :, 3], b[:, :, 3])
    x, y = a.copy(), b.copy()
    x[:, :, 3] = y[:, :, 3] = common
    edge = measure(ref, x, y)

    def side(mask, kind):
        return dict(
            iou=float((mask & target).sum() / (mask | target).sum()),
            rgb=edge[kind][0],
            drift=edge[kind][1],
        )

    return dict(before=side(old, "original"), after=side(new, "anchored"))


def audit():
    scales = json.loads((OUT / "scales.json").read_text())
    result = {}
    panel = Image.new("RGB", (780, 48 + len(KEYS) * 210), "white")
    draw = ImageDraw.Draw(panel)
    draw.rectangle((0, 0, 780, 48), fill="#173449")
    for j, label in enumerate(
        ["Referência", "Antes", "Forma e pintura" if REPAINT else "Proporções 3D"]
    ):
        draw.text(
            (130 + 260 * j, 24),
            label,
            anchor="mm",
            fill="white",
            font=ImageFont.truetype("arial.ttf", 21),
        )
    for n, k in enumerate(KEYS):
        ref = [input_brightness(v) for v in views(read(HOME, k))]
        before = views(read(PRIOR, k + "-spread"))
        after = views(read(OUT, k))
        rows = [scores(a, b, c) for a, b, c in zip(ref, before, after, strict=True)]
        idx = int(np.argmin([r["before"]["iou"] for r in rows]))
        frames = [Image.fromarray(t[idx]) for t in (ref, before, after)]
        bounds = np.array([im.getchannel("A").getbbox() for im in frames])
        box = tuple([*bounds[:, :2].min(0), *bounds[:, 2:].max(0)])
        for j, im in enumerate(frames):
            pic = im.crop(box)
            pic.thumbnail((250, 202), Image.Resampling.LANCZOS)
            panel.paste(
                pic,
                (130 + 260 * j - pic.width // 2, 153 + 210 * n - pic.height // 2),
                pic,
            )
        result[k] = dict(view=idx, scale=scales[k], views=rows)
    panel.save(OUT / "comparison.png")
    (ROOT / f"docs/experimentos/{RUN}.json").write_text(
        json.dumps(result, indent=2) + "\n"
    )


if __name__ == "__main__":
    prepare()
    audit()
