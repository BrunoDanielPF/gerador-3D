"""Mask study on the static geometry controls. Export named, closed GLB parts."""

from study_part_geometry import (
    output,
    cases,
    source,
    mesh,
    meta,
    evidence,
    features,
    digest,
)
from report_projection import ROOT
from report_part_geometry import render
from app.volume_parts import separate
from app.coherent_control import known_cameras
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import json
import trimesh
import zipfile
import shutil

run = output.parent / "volumes-v1"
docs = ROOT / "docs/images/volumes"
palette = {
    "body": "#9eaec2",
    "hat": "#faa848",
    "ornament": "#faa848",
    "ear_minus": "#41d4c2",
    "ear_plus": "#41d4c2",
    "muzzle": "#fb7688",
    "whiskers_minus": "#ae87ff",
    "whiskers_plus": "#ae87ff",
}


def color(name):
    return tuple(bytes.fromhex(palette[name][1:]))


def export(key):
    folder = source(key)
    data = json.loads((folder / "observations.json").read_text(encoding="utf8"))
    assert len(data["sha256"]) == 8 and all(
        digest(folder / "references" / (k + ".png")) == v
        for k, v in data["sha256"].items()
    )
    plan = evidence(folder / "references", data["head_zones"])
    if plan:
        plan["features"] = features(plan, data)
    dest = run / key
    dest.mkdir(parents=True, exist_ok=True)
    records = []
    for level, lod in enumerate(meta(folder)["lods"]):
        file = lod["file"]
        original = mesh(output / key, file)
        parts, masks = separate(original, plan)
        path = dest / file
        if not masks:
            shutil.copyfile(output / key / file, path)
        else:
            scene = trimesh.Scene()
            for label, obj in parts.items():
                obj.visual.vertex_colors = [*color(label), 255]
                scene.add_geometry(obj, node_name=label, geom_name=label)
            scene.export(path)
        loaded = trimesh.load(path, force="scene", process=False)
        if masks:
            assert set(loaded.geometry) == set(parts)
            assert all(
                o.is_volume and o.area_faces.min() > 0 for o in loaded.geometry.values()
            )
        delta = abs(
            sum(o.volume for o in loaded.geometry.values()) / original.volume - 1
        )
        assert delta < 1e-5
        records.append(
            dict(
                parts=list(parts),
                triangles=sum(len(o.faces) for o in loaded.geometry.values()),
                relative_error=float(delta),
            )
        )
        print(key, level, len(parts) - 1, records[-1]["triangles"], delta, flush=True)
        if level == 0:
            for name, mask in masks.items():
                Image.fromarray(mask).save(dest / (name + ".png"))
            panel = preview(key, folder, original, parts, masks)
    (dest / "report.json").write_text(json.dumps(records, indent=2))
    return panel


def preview(key, folder, base, parts, masks):
    ref = Image.open(folder / "references/front.png").convert("RGBA").resize((512, 512))
    image = np.array(ref)
    for label, mask in masks.items():
        image[mask, :3] = color(label)
    x, y, u, v = ref.getbbox()
    if masks:
        v = y + int((v - y) * 0.4)
    cameras = known_cameras(base)
    role = "front_left" if key != "cat" else "front"
    view = {role: cameras[role]}

    def shot(obj, clay=False):
        image = render(obj, view, clay)[role]
        if not clay:
            light = render(obj, view, True)[role]
            image[:, :, :3] *= 0.26 + light[:, :, 2:3]
        return Image.fromarray(np.uint8(np.clip(image * 255, 0, 255)))

    before = shot(base, True)
    x0, y0, x1, y1 = before.getbbox()
    copies = []
    for name, part in parts.items():
        obj = trimesh.Trimesh(part.vertices, part.faces, process=False)
        obj.visual.vertex_colors = [*color(name), 255]
        copies.append(obj)
    joined = shot(trimesh.util.concatenate(copies))
    for name, piece in zip(parts, copies):
        if name == "body":
            continue
        sign = -1 if name.endswith("minus") else 1
        move = (
            (0, 0.09, 0)
            if name in ("hat", "ornament")
            else (0, 0, 0.13) if name == "muzzle" else (sign * 0.09, 0.022, 0)
        )
        piece.apply_translation(np.array(move) * base.extents[1])
    apart = shot(trimesh.util.concatenate(copies))
    if masks:
        low = y0 + int(0.42 * (y1 - y0))
        coords = np.where(np.asarray(apart)[:low, :, 3] > 0)
        box = (
            int(coords[1].min()) - 5,
            int(coords[0].min()) - 5,
            int(coords[1].max()) + 6,
            low,
        )
    else:
        box = before.getbbox()
    return [Image.fromarray(image).crop((x, y, u, v))] + [
        im.crop(box) for im in (before, joined, apart)
    ]


if __name__ == "__main__":
    docs.mkdir(parents=True, exist_ok=True)
    board = Image.new("RGB", (1200, 1052), "#142333")
    draw = ImageDraw.Draw(board)
    for i, label in enumerate(
        ["Máscara frontal", "Antes", "Volumes", "Peças afastadas"]
    ):
        draw.text(
            (150 + 300 * i, 26),
            label,
            font=ImageFont.truetype("arialbd.ttf", 22),
            fill="white",
            anchor="mm",
        )
    for j, key in enumerate(cases):
        for i, tile in enumerate(export(key)):
            scale = min(286 / tile.width, 238 / tile.height)
            tile = tile.resize(
                (round(scale * tile.width), round(scale * tile.height)),
                Image.Resampling.LANCZOS,
            )
            board.paste(
                tile,
                (150 + i * 300 - tile.width // 2, 177 + j * 250 - tile.height // 2),
                tile,
            )
    board.save(docs / "compare.png")
    with zipfile.ZipFile(run / "volumes.zip", "w", zipfile.ZIP_DEFLATED) as archive:
        for key in cases:
            for path in (run / key).iterdir():
                archive.write(path, path.relative_to(run))
