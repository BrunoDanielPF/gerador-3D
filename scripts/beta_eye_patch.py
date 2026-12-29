"""Local comparison of confirmed eye patches in unlit Godot exports."""

from pathlib import Path
import json
import sys
from PIL import Image, ImageDraw, ImageFont
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_manifest import HOME, ROOT, sha
from scripts.beta_wheel_review import godot
from scripts.check_silhouette import read, tile, score
from scripts.beta_faces import local_scores
from app.asset_attributes import load_paint_mesh
from private_studio.paint_package import update
from private_studio.eye_patch import fit, variants, ROLES
from app.regional_projection import grid

KEYS = [
    "animatedwomen__Female_Dress",
    "animatedwomen__Female_Casual",
    "animatedwomen__Female_TankTop",
    "animatedmen__Male_Casual",
    "animatedmen__Male_Suit",
    "cutemonsters__Cyclops",
    "cutemonsters__Bat",
    "cutemonsters__Cthulhu",
    "farmanimal__Cow",
    "cars__Taxi",
    "furniture__Plant",
    "farmanimal__Zebra",
]
OUT = HOME.parent / "eye-patch"
METHODS = ["front", "matched", "selective"]


def prepare():
    src = OUT / "source"
    src.mkdir(exist_ok=True, parents=True)
    items = []
    boxes = {}
    for k in KEYS:
        job = HOME / "jobs" / k
        path = job / "model.glb"
        if sha(path) != sha(HOME / "review/source" / (k + ".glb")):
            raise ValueError("Control changed")
        mesh = load_paint_mesh(path)
        result = fit(mesh, job)
        if result is None:
            boxes[k] = None
            continue
        boxes[k] = {
            role: [[c.tolist(), w.tolist()] for c, w, s in result[0][role]]
            for role in ROLES
        }
        for method, texture in variants(mesh, result, job).items():
            out = OUT / k / method
            out.mkdir(exist_ok=True, parents=True)
            update(
                job,
                out,
                "model.glb",
                np.asarray(mesh.visual.material.baseColorTexture.convert("RGB")),
                texture,
            )
            tag = k + "-" + method
            (src / (tag + ".glb")).write_bytes((out / "model.glb").read_bytes())
            items.append(dict(id=tag, unlit=True))
        print(k, flush=True)
    (OUT / "sources.json").write_text(json.dumps(items))
    (OUT / "boxes.json").write_text(json.dumps(boxes))
    godot(OUT, "render_beta.gd", [], False)


def passes(regions, checks):
    if not regions or any(row is None for row in regions.values()):
        return False
    delta = np.asarray(list(regions.values()))[:, [3, 0], :]
    delta = delta[:, 0] - delta[:, 1]
    return bool(
        set(regions) == set(checks) == set(ROLES)
        and all(c["compared"] and not c["changed"] for c in checks.values())
        and np.isfinite(delta).all()
        and (delta <= [0.25, 0.006]).all()
        and (delta.mean(0) <= 0).all()
        and delta.min() < 0
    )


def crop(images, job, role, features):
    with Image.open(job / "references" / (role + ".png")) as im:
        center, width = grid(np.asarray(im)[:, :, 3] > 127)
    origin, span = grid(images[0][:, :, 3] > 127)
    scale = span / width
    data = np.array(features)
    mask = np.zeros(images[0].shape[:2], bool)
    for c, w in data:
        start = np.floor((c - w / 2 - center) * scale + origin).astype(int).clip(0, 768)
        end = np.ceil((c + w / 2 - center) * scale + origin).astype(int).clip(0, 768)
        mask[start[1] : end[1], start[0] : end[0]] = True
    changed = (images[1][mask, :3] != images[-1][mask, :3]).any(1)
    point = (data[:, 0].mean(0) - center) * scale + origin
    diameter = max(
        44,
        int(
            scale
            * max(data[:, 1].max() * 2.35, np.ptp(data[:, 0, 0]) + data[:, 1].max() * 3)
        ),
    )
    x, y = np.rint(point - diameter / 2).astype(int).clip(0, 768 - diameter)
    return [a[y : y + diameter, x : x + diameter] for a in images], dict(
        compared=int(mask.sum()), changed=int(changed.sum())
    )


def audit():
    boxes = json.loads((OUT / "boxes.json").read_text())
    n = sum(entry is not None for entry in boxes.values())
    boards = {r: Image.new("RGB", (900, 42 + 180 * n), "white") for r in ROLES}
    report = {}
    index = 0
    for k, entry in boxes.items():
        if entry is None:
            report[k] = None
            continue
        atlases = [read(HOME, k), read(HOME / "review", k)] + [
            read(OUT, k + "-" + m) for m in METHODS
        ]
        if any(
            not np.array_equal(a[:, :, 3], atlases[1][:, :, 3]) for a in atlases[2:]
        ):
            raise ValueError("Silhouette changed")
        regions = {}
        checks = {}
        whole = []
        for i in range(8):
            images = [tile(a, i) for a in atlases]
            whole.append(
                [score([images[0], images[1], im])[1][1:] for im in images[1:]]
            )
            if i not in [0, 1, 7]:
                continue
            role = {0: "front", 1: "front_left", 7: "front_right"}[i]
            faces, checks[role] = crop(images, HOME / "jobs" / k, role, entry[role])
            regions[role] = local_scores(faces)
            board = boards[role]
            d = ImageDraw.Draw(board)
            d.rectangle((0, 0, 900, 42), fill="#17344b")
            for j, title in enumerate(
                ["Entrada", "Original", "Frente", "Ajuste 3D", "Seletiva"]
            ):
                d.text(
                    (90 + 180 * j, 21),
                    title,
                    fill="white",
                    anchor="mm",
                    font=ImageFont.load_default(18),
                )
                pic = Image.fromarray(faces[j]).resize(
                    (178, 178), Image.Resampling.LANCZOS
                )
                board.paste(pic, (1 + j * 180, 43 + 180 * index), pic)
        report[k] = dict(
            regions=regions,
            eyes=checks,
            selective_pass=passes(regions, checks),
            whole=np.round(whole, 6).tolist(),
        )
        index += 1
    for role, board in boards.items():
        board.save(OUT / (role + ".png"))
    (ROOT / "docs/experimentos/eye-patch.json").write_text(
        json.dumps(report, indent=2) + "\n"
    )


if __name__ == "__main__":
    prepare()
    audit()
