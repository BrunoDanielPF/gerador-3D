"""Independent wheel material inferred from opposite sidewall observations."""

import copy
import io
import json
from pathlib import Path
import struct

import cv2
import numpy as np
from PIL import Image
import pygltflib as gl
import trimesh

from app.texturing import rasterize_uv
from .tire import NAMES, array
from .paint_package import image_and_buffer


def ring(image, box):
    a, b, w, h = box
    if min(w, h) < 10 or not 0.65 < w / h < 1.45:
        return None
    y, x = np.indices(image.shape[:2])
    r = np.hypot((x - a) / w, (y - b) / h)
    mask = (y > b) & (r > 0.70) & (r < 0.90) & (image[:, :, 3] > 220)
    pixels = image[mask, :3].astype(float)
    if len(pixels) < 0.22 * w * h:
        return None
    color = np.median(pixels, axis=0)
    if color.max() > 90 or np.mean(np.abs(pixels - color).max(axis=1) < 40) < 0.58:
        return None
    return color


def palette(folder, proposal):
    from app.coherent_control import known_cameras
    from app.regional_projection import grid

    fit = proposal.get("fit", {})
    if proposal.get("kind") != "wheels" or not fit.get("applied"):
        return None
    colors = []
    offsets = []
    mesh = trimesh.load(folder / "model.glb", force="mesh", process=False)
    cameras = known_cameras(mesh)
    for role in ["left", "right"]:
        boxes = fit.get("observations", {}).get(role, [])
        if len(boxes) != 2:
            return None
        with Image.open(folder / "references" / (role + ".png")) as im:
            image = np.asarray(im.convert("RGBA").resize((512, 512)))
        # Detections were measured on renders of the GLB, not on the input sheet.
        matrix = cameras[role][1]
        clip = mesh.vertices @ matrix[:, :3].T + matrix[:, 3]
        xy = clip[:, :2] / clip[:, 3:] * [256, -256] + 256
        center, span = grid(image[:, :, 3] > 127)
        scale = span / np.ptp(xy, axis=0).max()
        shift = center - scale * (xy.min(0) + xy.max(0)) / 2
        for box in boxes:
            loc = np.array(box) * scale
            loc[:2] += shift
            # Snap only a small ground discrepancy within the central wheel strip.
            strip = image[
                :,
                max(0, round(loc[0] - 0.25 * loc[2])) : round(loc[0] + 0.25 * loc[2]),
                3,
            ]
            rows = np.flatnonzero((strip > 220).sum(1) > strip.shape[1] * 0.5)
            if not len(rows):
                return None
            offsets.append((rows[-1] - loc[3] - loc[1]) / loc[3])
            loc[1] = rows[-1] - loc[3]
            col = ring(image, loc)
            if col is None:
                return None
            colors.append(col)
    if (
        max(map(abs, offsets)) > 0.5
        or np.ptp(offsets) > 0.25
        or np.ptp(colors, axis=0).max() > 30
    ):
        return None
    return np.rint(np.median(colors, axis=0)).astype("uint8")


def inner_wall(x, outer, thickness):
    if (
        not np.isfinite([outer, thickness]).all()
        or outer <= thickness
        or thickness <= 0
    ):
        raise ValueError("Invalid sidewall")
    return x < outer - thickness * 0.55


def regions(path, size, *, thickness=None):
    doc = gl.GLTF2.load(str(path))
    blob = doc.binary_blob()
    nodes = {node.name: node for node in doc.nodes}
    hub = np.zeros((size, size), bool)
    band = hub.copy()
    for name in sorted(NAMES):
        pivot = np.asarray(nodes["Bone" + name].translation)
        prim = doc.meshes[nodes[name].mesh].primitives[0]
        xyz = array(doc, blob, prim.attributes.POSITION, "<f4", 3)
        uv = array(doc, blob, prim.attributes.TEXCOORD_0, "<f4", 2)
        dtype = {gl.UNSIGNED_SHORT: "<u2", gl.UNSIGNED_INT: "<u4"}[
            doc.accessors[prim.indices].componentType
        ]
        triangles = array(doc, blob, prim.indices, dtype, 1).reshape(-1, 3)
        mesh = trimesh.Trimesh(xyz, triangles, process=False)
        pos, _ = rasterize_uv(mesh, triangles, uv, np.arange(len(uv)), size)
        occupied = pos[:, :, 3] > 0.5
        radius = np.linalg.norm(xyz[:, 1:] - pivot[1:], axis=1).max()
        if radius <= 0 or not occupied.any():
            raise ValueError("Invalid wheel coordinates")
        radial = np.linalg.norm(pos[occupied, 1:3] - pivot[1:], axis=1) / radius
        outer = (pos[occupied, 0] - pivot[0]) * np.sign(pivot[0])
        # Protect the rim and the visible face of the hub, including stamped designs.
        safe = (radial > 0.82) | ((radial > 0.72) & (outer < 0))
        if thickness is not None:
            side = np.sign(pivot[0])
            safe |= inner_wall(
                pos[occupied, 0] * side, (xyz[:, 0] * side).max(), thickness
            )
        hub[occupied] |= ~safe
        band[occupied] |= safe
    protected = cv2.dilate(hub.astype("uint8"), np.ones((3, 3), "uint8")) > 0
    return band & ~protected, protected


def recolor(img, mask, color):
    delta = img.astype(float) - color
    foreign = mask & (delta.max(2) > 65) & (img.max(2) > 100)
    result = img.copy()
    result[foreign] = color
    return result, foreign


def restore_hub(repaint, original, protected):
    from .paint import FALLBACK

    if (
        original.shape != repaint.shape
        or original.dtype != np.uint8
        or repaint.dtype != np.uint8
        or protected.dtype != bool
        or protected.shape != repaint.shape[:2]
    ):
        raise ValueError("Incompatible wheel sources")
    distance = np.max(np.abs(original.astype(np.int16) - FALLBACK), axis=2)
    use = protected & (distance > 12) & np.any(repaint != original, axis=2)
    restored = repaint.copy()
    restored[use] = original[use]
    return restored, int(use.sum())


def separate(source, dest, color, *, hub_source=None, thickness=None):
    source, dest = Path(source), Path(dest)
    if source.resolve() == dest.resolve():
        raise ValueError("Use a copy")
    img, binary, _ = image_and_buffer(source)
    if img.shape[0] != img.shape[1]:
        raise ValueError("Expected square atlas")
    band, protected = regions(source, len(img), thickness=thickness)
    new, changed = recolor(img, band, color)
    if not changed.any() or (protected & changed).any():
        return None
    restored = 0
    if hub_source is not None:
        new, restored = restore_hub(new, hub_source, protected)
    raw = source.read_bytes()
    size = struct.unpack_from("<I", raw, 12)[0]
    doc = json.loads(raw[20 : 20 + size])
    ids = {node["mesh"] for node in doc["nodes"] if node.get("name") in NAMES}
    if len(ids) != 4 or any(
        n.get("mesh") in ids and n.get("name") not in NAMES for n in doc["nodes"]
    ):
        raise ValueError("Wheel mesh is shared")
    encoded = io.BytesIO()
    Image.fromarray(new).save(encoded, format="PNG")
    png = encoded.getvalue()
    doc["bufferViews"].append(
        dict(buffer=0, byteOffset=len(binary), byteLength=len(png))
    )
    doc["images"].append(
        dict(bufferView=len(doc["bufferViews"]) - 1, mimeType="image/png")
    )
    mat = copy.deepcopy(doc["materials"][0])
    tag = mat["pbrMetallicRoughness"]["baseColorTexture"]
    texture = copy.deepcopy(doc["textures"][tag["index"]])
    texture["source"] = len(doc["images"]) - 1
    doc["textures"].append(texture)
    tag["index"] = len(doc["textures"]) - 1
    mat["name"] = "WheelSurface"
    doc["materials"].append(mat)
    for i in ids:
        (prim,) = doc["meshes"][i]["primitives"]
        if prim.get("material") != 0:
            raise ValueError("Unexpected input material")
        prim["material"] = 1
    blob = binary + png + b"\0" * (-len(png) % 4)
    doc["buffers"][0]["byteLength"] = len(blob)
    body = json.dumps(doc, separators=(",", ":")).encode()
    body += b" " * (-len(body) % 4)
    dest.write_bytes(
        struct.pack("<4sII", b"glTF", 2, 28 + len(body) + len(blob))
        + struct.pack("<II", len(body), 0x4E4F534A)
        + body
        + struct.pack("<II", len(blob), 0x004E4942)
        + blob
    )
    return dict(
        color=color.tolist(),
        band=int(band.sum()),
        changed=int(changed.sum()),
        protected=int(protected.sum()),
        restored=restored,
        extra_bytes=dest.stat().st_size - source.stat().st_size,
    )
