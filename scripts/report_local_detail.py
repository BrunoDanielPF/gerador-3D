from study_local_detail import (
    load,
    docs,
    run,
    render,
    references,
    novel,
    cases,
    character,
    labelmesh,
)
from validate_local_motion import pose
from PIL import Image, ImageDraw, ImageFont
import json
import zipfile
import trimesh
import numpy as np


def row(key):
    folder = run / key
    obj, parts, cams = load(key)
    path = folder / "result.glb"
    if key in novel:
        final = trimesh.load(path, force="mesh", process=False)
        truth = render(labelmesh(character(key, True)), cams, 512)
        means = []
        for suffix in ("-base", ""):
            scores = []
            for role, frame in truth.items():
                labels = np.rint(frame[:, :, 0] * 255 / 22)
                proposed = np.array(Image.open(folder / (role + suffix + ".png")))
                for i, name in enumerate(parts, 1):
                    if (
                        name.startswith(("ear", "nose", "muzzle"))
                        and (labels == i).sum() > 50
                    ):
                        scores.append(
                            float(
                                ((labels == i) & (proposed == i)).sum()
                                / ((labels == i) | (proposed == i)).sum()
                            )
                        )
            means.append(float(np.mean(scores)))
        (folder / "iou.json").write_text(json.dumps(means))
        print(key, means)
    elif key == "chest":
        final = obj
    else:
        assert json.loads((folder / "motion.json").read_text())["accepted"]
        final = pose(path, 4)
        obj = pose(folder / "geometry.glb", 4)
    role = "front_left" if key in novel else "front"
    cam = {role: cams[role]}
    frames = render(obj, cam, 640)
    ref = references(key, cam, frames, 640)[role]
    a = frames[role]
    b = render(final, cam, 640)[role]
    masks = np.array(
        Image.open(folder / (role + ".png")).resize(
            (640, 640), Image.Resampling.NEAREST
        )
    )
    overlay = ref.copy()
    for i, name in enumerate(parts, 1):
        if name.lower() in ("head", "body"):
            continue
        col = (
            (48, 212, 191)
            if name.startswith("ear")
            else (242, 129, 154) if name == "muzzle" else (167, 139, 250)
        )
        overlay[masks == i, :3] = np.array(col) * 0.78 + overlay[masks == i, :3] * 0.22
    images = [Image.fromarray(ref), Image.fromarray(overlay)] + [
        Image.fromarray(np.uint8(np.clip(f * 255, 0, 255))) for f in (a, b)
    ]
    x, y, u, v = images[0].getbbox()
    if key in novel:
        box = (x - 22, y - 14, u + 22, y + int(0.72 * (v - y)))
    elif key == "chest":
        box = (x - 12, y - 12, u + 12, v + 12)
    else:
        yy, xx = np.where(ref[y : y + int(0.28 * (v - y)), :, 3] > 127)
        mid = int((xx.min() + xx.max()) / 2)
        radius = max(round(0.255 * (v - y)), int(0.58 * np.ptp(xx)))
        box = (mid - radius, y - 15, mid + radius, y + int(1.58 * radius))
    return [im.crop(box) for im in images]


def board(keys, file):
    w, h = 290, 266
    im = Image.new("RGB", (4 * w, len(keys) * h + 52), "#142333")
    d = ImageDraw.Draw(im)
    for i, title in enumerate(["Referência", "Máscaras", "Anterior", "Atual"]):
        d.text(
            (w * i + w // 2, 26),
            title,
            font=ImageFont.truetype("arialbd.ttf", 22),
            anchor="mm",
            fill="white",
        )
    for j, k in enumerate(keys):
        for i, tile in enumerate(row(k)):
            scale = min((w - 8) / tile.width, (h - 8) / tile.height)
            tile = tile.resize(
                (round(tile.width * scale), round(tile.height * scale)),
                Image.Resampling.LANCZOS,
            )
            im.paste(
                tile,
                (w * i + (w - tile.width) // 2, 52 + j * h + (h - tile.height) // 2),
                tile,
            )
    im.save(docs / file)


if __name__ == "__main__":
    docs.mkdir(exist_ok=True, parents=True)
    board(novel, "synthetic.png")
    board(cases, "motion.png")
    with zipfile.ZipFile(run / "results.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for k in (*cases, *novel):
            for path in (run / k).iterdir():
                if path.name == "result.glb" or path.suffix in (".png", ".json"):
                    z.write(path, path.relative_to(run))
