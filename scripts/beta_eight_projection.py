"""Isolate the initial observation sampler on identical exported triangles and UVs."""

import json
import sys
from pathlib import Path
import numpy as np
import trimesh
from PIL import Image, ImageDraw, ImageFont, ImageEnhance

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_surface_owner import (
    HOME,
    ROOT,
    KEYS,
    read,
    views,
    godot,
    measure,
    update,
)
from scripts.beta_manifest import sha
from app.mesh import godot_transform
from app.turnaround import CANONICAL_AZIMUTHS
from app.texturing import camera_matrices, fit_reference_camera

TRANSFER = "--transfer" in sys.argv
PARALLEL = TRANSFER or "--parallel" in sys.argv
if TRANSFER:
    KEYS = ["rpg__Book", "animatedmech__Mike", "cars__Taxi", "cars__SUV", *KEYS]
RUN = "parallel-projection" if PARALLEL else "eight-projection"
if TRANSFER:
    RUN = "parallel-transfer"
OUT = HOME.parent / RUN


def cameras(job, folder):
    meta = json.loads((job / "metadata.json").read_text(encoding="utf8"))
    names = list(CANONICAL_AZIMUTHS)
    refs = {k: job / "references" / (k + ".png") for k in names}
    evidence = json.loads((job / "observations.json").read_text())
    if any(sha(path) != evidence["sha256"][k] for k, path in refs.items()):
        raise ValueError("Input changed")
    images = {k: Image.open(path).convert("RGBA") for k, path in refs.items()}
    with np.load(job / "reconstruction.npz") as src:
        mesh = trimesh.Trimesh(src["vertices"], src["faces"], process=False)
    transform = godot_transform(mesh, meta["settings"]["size_m"])
    coarse = (
        mesh.simplify_quadric_decimation(face_count=8000)
        if len(mesh.faces) > 8000
        else mesh
    )
    fitted = meta["reference_cameras"].copy()
    if set(fitted) != set(names[:4]):
        raise ValueError("Expected four control views")
    cache = folder / "fit.json"
    hashes = [
        sha(job / name)
        for name in ("reconstruction.npz", "observations.json", "metadata.json")
    ]
    if cache.exists():
        record = json.loads(cache.read_text())
        if hashes != record["hashes"]:
            raise ValueError("Stale cameras")
        fitted = record["cameras"]
    else:
        for name in names[4:]:
            fitted[name], _ = fit_reference_camera(
                coarse,
                images[name],
                color_weight=0,
                azimuth_hint=CANONICAL_AZIMUTHS[name],
            )
        cache.write_text(json.dumps(dict(hashes=hashes, cameras=fitted)))
    result = {}
    for name in names:
        camera = fitted[name].copy()
        matrix, eye, _ = camera_matrices(camera["parameters"], camera["center"])
        pos = trimesh.transform_points([eye], transform)[0]
        if name in names[:4] and not np.allclose(pos, camera["position"], atol=1e-5):
            raise ValueError("Inconsistent coordinate systems")
        camera["position"] = pos
        result[name] = (images[name], camera, matrix @ np.linalg.inv(transform))
    return result


MODES = ["4", "8", "original", "spread" if PARALLEL else "limited"]


if TRANSFER:
    MODES = ["original", "8", "spread", "transport"]


def prepare():
    from private_studio.diagonal_fill import project, parallel_cameras
    from app.asset_attributes import load_paint_mesh

    src = OUT / "source"
    src.mkdir(parents=True, exist_ok=True)
    items = []
    report = {}
    for key in KEYS:
        folder = OUT / key
        folder.mkdir(parents=True, exist_ok=True)
        job = HOME / "jobs" / key
        mesh = load_paint_mesh(job / "model.glb")
        fitted = parallel_cameras(mesh, job) if PARALLEL else cameras(job, folder)
        old = np.asarray(mesh.visual.material.baseColorTexture.convert("RGB"))
        with Image.open(job / "diagnostics/model-conflicts.png") as image:
            conflicts = np.asarray(image.convert("RGB"))
        variants, stats = project(
            mesh, fitted, conflicts, spread=PARALLEL, compare_transport=TRANSFER
        )
        print(key, stats, flush=True)
        report[key] = dict(
            counts=stats,
            enabled=[k for k, (_, c, _) in fitted.items() if c["projection_enabled"]],
        )
        for method in MODES:
            tag = key + "-" + method
            stage = job
            if method != "original":
                stage = folder / method
                stage.mkdir(exist_ok=True)
                update(job, stage, "model.glb", old, variants[method])
            (src / (tag + ".glb")).write_bytes((stage / "model.glb").read_bytes())
            items.append(dict(id=tag, unlit=True))
    (OUT / "sources.json").write_text(json.dumps(items))
    (OUT / "plan.json").write_text(json.dumps(report))
    godot(OUT, "render_beta.gd", [], False)


def input_brightness(frame):
    # Reproduce beta_manifest.pack before white compositing, keeping the atlas mask.
    image = Image.fromarray(frame)
    rgb = ImageEnhance.Brightness(image.convert("RGB")).enhance(0.85)
    rgb.putalpha(image.getchannel("A"))
    return np.asarray(rgb)


def audit():
    report = json.loads((OUT / "plan.json").read_text())
    pairs = [
        (MODES[:2], ["Inicial · 4", "Inicial · 8"]),
        (MODES[2:], ["Exportado", "Paralela + difusão" if PARALLEL else "Lacunas · 8"]),
    ]
    if TRANSFER:
        pairs.append((["original", "spread"], ["Original", "Difusão"]))
    for pair, titles in pairs:
        if TRANSFER and pair[1] != "spread":
            titles = (
                ["Original", "8 vistas"]
                if pair[1] == "8"
                else ["Difusão", "Vizinho 3D"]
            )
        board = Image.new("RGB", (720, 48 + 220 * len(KEYS)), "white")
        draw = ImageDraw.Draw(board)
        draw.rectangle((0, 0, 720, 48), fill="#173449")
        for j, title in enumerate(["Referência", *titles]):
            draw.text(
                (120 + 240 * j, 24),
                title,
                anchor="mm",
                font=ImageFont.truetype("arial.ttf", 22),
                fill="white",
            )
        for n, key in enumerate(KEYS):
            ref = views(read(HOME, key))
            frames = [views(read(OUT, key + "-" + m)) for m in pair]
            if TRANSFER and pair[0] == "spread":
                original = views(read(OUT, key + "-original"))
                if any(
                    not np.array_equal(a[:, :, 3], b[:, :, 3])
                    for a, b in zip(original, frames[0], strict=True)
                ):
                    raise ValueError("Changed silhouette")
            scores = [measure(a, b, c) for a, b, c in zip(ref, *frames, strict=True)]
            for m, kind in zip(pair, ["original", "anchored"], strict=True):
                report[key][m] = [r[kind] for r in scores]
                print(key, m, np.mean(report[key][m], axis=0)[:2])
            if TRANSFER:
                ref = [input_brightness(a) for a in ref]
                matched = report[key].setdefault("input_brightness", {})
                scores = [
                    measure(a, b, c) for a, b, c in zip(ref, *frames, strict=True)
                ]
                for m, kind in zip(pair, ["original", "anchored"], strict=True):
                    matched[m] = [r[kind] for r in scores]
            for j, frame in enumerate([ref, *frames]):
                pic = Image.fromarray(frame[1])
                pic = pic.crop(pic.getchannel("A").getbbox())
                pic.thumbnail((230, 212), Image.Resampling.LANCZOS)
                board.paste(
                    pic,
                    (120 + 240 * j - pic.width // 2, 158 + 220 * n - pic.height // 2),
                    pic,
                )
        board.save(OUT / (pair[1] + ".png"))
    (ROOT / "docs/experimentos" / (RUN + ".json")).write_text(
        json.dumps(report, indent=2) + "\n"
    )


if __name__ == "__main__":
    prepare()
    audit()
