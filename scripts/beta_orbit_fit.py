"""Compare vertical alignment and scaling while retaining UVs and texture bytes."""

from pathlib import Path
import json
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_recess_lod import (
    HOME,
    ROOT,
    TRIAL,
    godot,
    read,
    tile,
    load_paint_mesh,
    image_and_buffer,
    measure,
    eye_band,
)
from private_studio.orbit_fit import observations, fit, warp, validate
from private_studio.tire import gl, array

OUT = TRIAL / "fit"
KEYS = [
    "cutemonsters__" + s
    for s in ("Skull", "Bat", "Ghost", "Mushroom", "Alien", "Cyclops", "Tree")
]
METHODS = ["shift", "stretch"]


def export(src, dest, rows, params, stretch):
    return export_field(
        src, dest, lambda mesh: warp(mesh.vertices, mesh.bounds, rows, params, stretch)
    )


def export_field(src, dest, field, transport=None):
    mesh = load_paint_mesh(src)
    doc = gl.GLTF2.load(str(src))
    if (
        len(doc.meshes) != 1
        or len(doc.meshes[0].primitives) != 1
        or doc.skins
        or doc.animations
    ):
        raise ValueError("Static mesh only")
    attr = doc.meshes[0].primitives[0].attributes
    if (attr.TANGENT is not None and transport is None) or attr.NORMAL is None:
        raise ValueError("Unexpected shading")
    raw = bytearray(doc.binary_blob())
    points = array(doc, raw, attr.POSITION, "<f4", 3)
    if not np.array_equal(points, mesh.vertices):
        raise ValueError("Transformed coordinates")
    result = field(mesh).astype("f")
    quality = validate(mesh.vertices, result, mesh.faces)
    moved = np.any(result != points, axis=1)
    points[:] = result
    acc = doc.accessors[attr.POSITION]
    acc.min, acc.max = points.min(0).tolist(), points.max(0).tolist()
    normals = array(doc, raw, attr.NORMAL, "<f4", 3)
    if transport is None:
        mesh.vertices = result
        adjacent = np.unique(mesh.faces[moved[mesh.faces].any(1)])
        normals[adjacent] = mesh.vertex_normals[adjacent]
    else:
        tangents = (
            array(doc, raw, attr.TANGENT, "<f4", 4)
            if attr.TANGENT is not None
            else None
        )
        transport(mesh.vertices, normals, tangents, moved)
    doc.set_binary_blob(bytes(raw))
    doc.save_binary(str(dest))
    check = load_paint_mesh(dest)
    if (
        not np.array_equal(check.vertices, result)
        or not np.array_equal(mesh.faces, check.faces)
        or not np.array_equal(mesh.visual.uv, check.visual.uv)
        or not np.array_equal(image_and_buffer(src)[0], image_and_buffer(dest)[0])
    ):
        raise ValueError("Invalid GLB")
    quality["vertices"] = int(moved.sum())
    return quality


def views(frame):
    return [tile(frame, i) for i in range(8)]


def prepare():
    src = OUT / "source"
    src.mkdir(exist_ok=True, parents=True)
    report = {}
    items = []
    for k in KEYS:
        ref = views(read(HOME, k))
        trials = [("original", HOME / "jobs" / k / "model.glb", HOME / "review", k)]
        if k.endswith("Skull"):
            for level in range(3):
                tag = f"{k}-{level}-repair"
                trials.append(
                    (
                        str(level),
                        TRIAL / "feather/source" / (tag + ".glb"),
                        TRIAL / "feather",
                        tag,
                    )
                )
        else:
            path = HOME.parent / "hidden-color"
            if (path / k / "nearest/model.glb").exists():
                trials.append(
                    ("paint", path / k / "nearest/model.glb", path, k + "-nearest")
                )
        for kind, path, folder, base in trials:
            tag = k + "-" + kind
            before = views(read(folder, base))
            rows = observations(ref, before)
            params = fit(rows) if rows else None
            print(tag, params, flush=True)
            report[tag] = dict(key=k, rows=rows, params=params)
            if not params:
                continue
            (src / (tag + ".glb")).write_bytes(path.read_bytes())
            items.append(dict(id=tag, unlit=True))
            for method in METHODS:
                name = tag + "-" + method
                report[tag][method] = export(
                    path, src / (name + ".glb"), rows, params, method == "stretch"
                )
                items.append(dict(id=name, unlit=True))
    (OUT / "sources.json").write_text(json.dumps(items))
    (OUT / "report.json").write_text(json.dumps(report))
    godot(OUT, "render_beta.gd", [], False)


def score(ref, frames):
    rows = []
    for r, image in zip(ref, frames, strict=True):
        a = r[:, :, 3] > 180
        b = image[:, :, 3] > 180
        iou = (a & b).sum() / (a | b).sum()
        vals = measure(r, image, image)["original"]
        rows.append([float(iou), *vals[:2]])
    return rows


def audit():
    report = json.loads((OUT / "report.json").read_text())
    tags = [
        tag
        for tag, r in report.items()
        if r["params"] and tag.endswith(("-0", "-paint"))
    ]
    board = Image.new("RGB", (840, 48 + 410 * len(tags)), "white")
    d = ImageDraw.Draw(board)
    d.rectangle((0, 0, 840, 48), fill="#173449")
    for i, t in enumerate(["Referência", "Controle", "Altura", "Altura e escala"]):
        d.text(
            (105 + i * 210, 24),
            t,
            anchor="mm",
            fill="white",
            font=ImageFont.truetype("arial.ttf", 21),
        )
    for tag, r in report.items():
        if not r["params"]:
            continue
        ref = views(read(HOME, r["key"]))
        for col, method in enumerate(["ref", "base", *METHODS]):
            frames = (
                ref
                if method == "ref"
                else views(read(OUT, tag + ("-" + method if method != "base" else "")))
            )
            if method != "ref":
                scores = score(ref, frames)
                detected = observations(ref, frames)
                r.setdefault(method, {}).update(scores=scores, detected=detected)
                if r["key"].endswith("Skull"):
                    r[method]["bands"] = [eye_band(frames[i]) for i in (0, 1, 2, 6, 7)]
                print(tag, method, np.mean(scores, 0).round(5))
            if tag not in tags:
                continue
            for line, i in enumerate([0, 1]):
                pic = Image.fromarray(frames[i])
                pic = pic.crop(pic.getchannel("A").getbbox())
                pic.thumbnail((204, 202), Image.Resampling.LANCZOS)
                board.paste(
                    pic,
                    (
                        105 + col * 210 - pic.width // 2,
                        150 + tags.index(tag) * 410 + line * 205 - pic.height // 2,
                    ),
                    pic,
                )
    board.save(OUT / "phone.png")
    (ROOT / "docs/experimentos/orbit-fit.json").write_text(
        json.dumps(report, indent=2) + "\n"
    )


if __name__ == "__main__":
    prepare()
    audit()
