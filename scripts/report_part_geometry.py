"""Independent 800 px comparison of serialized geometry, without texture."""

from study_part_geometry import output, cases, source, mesh
from report_projection import ROOT
from app.part_geometry import SurfaceRenderer, known_cameras, grid
from PIL import Image, ImageFont, ImageDraw
import numpy as np
import json
import trimesh
import cv2

dest = ROOT / "docs/images/part-geometry"
dest.mkdir(exist_ok=True, parents=True)


def render(obj, cameras, clay=True):
    renderer = SurfaceRenderer(obj, clay=clay)
    try:
        return {k: renderer.render(matrix, 800) for k, (_, matrix) in cameras.items()}
    finally:
        renderer.close()


def evaluate(key):
    folder = source(key)
    a, b = mesh(folder), mesh(output / key)
    cameras = known_cameras(a)
    old, new = render(a, cameras), render(b, cameras)
    shift = np.linalg.norm(a.vertices - b.vertices, axis=1) / a.extents[1]
    colors = np.tile(np.uint8([0, 0, 0, 255]), (len(shift), 1))
    colors[:, :3] = np.rint(255 * np.clip(shift[:, None] / 0.006, 0, 1)).astype("uint8")
    heat = render(
        trimesh.Trimesh(b.vertices, b.faces, vertex_colors=colors, process=False),
        cameras,
        False,
    )
    rows = {}
    errors = {}
    for role, frame in old.items():
        mask = frame[:, :, 3] > 0.5
        c, w = grid(mask)
        with Image.open(folder / "references" / (role + ".png")) as im:
            rgba = np.asarray(im.convert("RGBA"))
        origin, width = grid(rgba[:, :, 3] > 127)
        matrix = np.column_stack((np.eye(2) * w / width, c - origin * w / width))
        ref = cv2.warpAffine(rgba, matrix, (800, 800), flags=cv2.INTER_NEAREST)
        target = ref[:, :, 3] > 127
        errors[role] = [
            int(np.count_nonzero(target ^ m)) for m in (mask, new[role][:, :, 3] > 0.5)
        ]
        overlay = new[role].copy()
        amount = np.sqrt(heat[role][:, :, :1])
        overlay[:, :, :3] = (
            overlay[:, :, :3] * (1 - amount) + np.array([1, 0.38, 0.03]) * amount
        )
        frames = [Image.fromarray(ref)] + [
            Image.fromarray(np.uint8(np.clip(x * 255, 0, 255)))
            for x in (frame, new[role], overlay)
        ]
        x, y, u, v = frames[1].getbbox()
        if key == "chest":
            box = (x - 15, y - 15, u + 15, v + 15)
        else:
            # Center the crop on the upper silhouette, not the whole vehicle.
            region = mask[y : y + int(0.245 * (v - y))]
            xs = np.where(region)[1]
            mid = (int(xs.min()) + int(xs.max())) // 2
            radius = max(int(0.25 * (v - y)),int(np.ptp(xs)*.55))
            box = (mid - radius, y - 10, mid + radius, y - 10 + int(1.65 * radius))
        rows[role] = [im.crop(box) for im in frames]
    (output / key / "evaluation.json").write_text(json.dumps(errors, indent=2))
    print(
        key,
        np.sum(list(errors.values()), axis=0),
        round(shift.max() * 100, 3),
        errors,
        flush=True,
    )
    return rows


def board(rows, file, labels):
    w, h = 320, 264
    image = Image.new("RGB", (w * len(labels), h * len(rows) + 52), "#142333")
    draw = ImageDraw.Draw(image)
    font = ImageFont.truetype("arialbd.ttf", 22)
    for i, label in enumerate(labels):
        draw.text(((i + 0.5) * w, 26), label, fill="white", font=font, anchor="mm")
    for j, row in enumerate(rows):
        for i, im in enumerate(row):
            tile = im.copy()
            tile.thumbnail((w - 6, h - 6), Image.Resampling.LANCZOS)
            image.paste(
                tile,
                (w * i + (w - tile.width) // 2, 52 + j * h + (h - tile.height) // 2),
                tile,
            )
    image.save(dest / file)


if __name__ == "__main__":
    labels = ["Referência", "Antes", "Depois", "Deslocamento"]
    panel = []
    for k, role in zip(cases, ["front", "left", "front_left", "front"]):
        rows = evaluate(k)
        board(rows.values(), k + ".png", labels)
        panel.append(rows[role][1:])
    board(panel, "compare.png", labels[1:])
