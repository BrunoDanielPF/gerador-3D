"""Reopen serialized GLBs and compare in a fixed camera frame."""

from study_component_depth import (
    data,
    targets,
    run,
    ROOT,
    fresh,
    extra,
    cases,
    novel,
    render,
    metrics,
    joined,
    depth_error,
)
from app.component_depth import depth_maps
from app.local_detail import guarded
from PIL import Image, ImageFont, ImageDraw
import numpy as np
import trimesh
import json
import zipfile
import argparse
import cv2

docs = ROOT / "docs/images/component-depth"


def evaluate(k):
    folder = run / k
    info = json.loads((folder / "scores.json").read_text())
    a, parts, cams, path = data(k)
    file = folder / "result.glb"
    if info["choice"] == "control" and path:
        assert path.read_bytes() == file.read_bytes()
    if k in cases and k != "chest":
        b = joined(trimesh.load(file, force="scene", process=False).geometry)
    else:
        b = trimesh.load(file, force="mesh", process=False)
    x, y = [render(obj, cams, 640) for obj in (a, b)]
    refs, truth = targets(k, cams, x, 640)
    before, after = metrics(x, refs), metrics(y, refs)
    if info["choice"] != "control":
        assert guarded(before, after), k
        if truth is not None:
            assert np.all(np.array(depth_error(b, truth, cams)) <= info["depth_before"])
    else:
        # Independent GPU draws can differ at subpixel texture edges.
        np.testing.assert_array_equal(before[:, 0], after[:, 0])
        np.testing.assert_allclose(before[:, 1], after[:, 1], atol=0.001, rtol=0)
    print(
        k,
        info["choice"],
        info["tried"],
        before.mean(0).round(3),
        after.mean(0).round(3),
        flush=True,
    )
    r = "front_left" if k in extra else "front"
    frames = [Image.fromarray(refs[r])] + [
        Image.fromarray(np.uint8(im[r].clip(0, 1) * 255)) for im in (x, y)
    ]
    depth = depth_maps(b, {r: cams[r]}, 640)[r]
    valid = depth[:, :, 3] > 0.5
    eye = cams[r][0]["position"]
    distances = np.linalg.norm(depth[valid, :3] - eye, axis=1)
    lo, hi = np.percentile(distances, [1, 99])
    gray = np.zeros(valid.shape, "uint8")
    gray[valid] = np.uint8(255 * np.clip((hi - distances) / (hi - lo), 0, 1))
    heat = cv2.applyColorMap(gray, cv2.COLORMAP_TURBO)[:, :, ::-1]
    frames.append(Image.fromarray(np.dstack([heat, valid.astype("uint8") * 255])))
    boxes = np.array([im.getbbox() for im in frames])
    box = (*boxes[:, :2].min(0), *boxes[:, 2:].max(0))
    return [im.crop(box) for im in frames]


def board(keys, file):
    w, h = 304, 276
    board = Image.new("RGB", (w * 4, h * len(keys) + 52), "#142333")
    draw = ImageDraw.Draw(board)
    for i, label in enumerate(["Referência", "Antes", "Depois", "Profundidade"]):
        draw.text(
            (w * (i + 0.5), 26),
            label,
            font=ImageFont.truetype("arialbd.ttf", 22),
            anchor="mm",
            fill="white",
        )
    for j, k in enumerate(keys):
        for i, frame in enumerate(evaluate(k)):
            scale = min((w - 10) / frame.width, (h - 10) / frame.height)
            frame = frame.resize(
                (round(scale * frame.width), round(scale * frame.height)),
                Image.Resampling.LANCZOS,
            )
            board.paste(
                frame,
                (w * i + (w - frame.width) // 2, 52 + j * h + (h - frame.height) // 2),
                frame,
            )
    board.save(docs / file)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--fresh-only", action="store_true")
    args = parser.parse_args()
    docs.mkdir(exist_ok=True, parents=True)
    board(fresh, "fresh.png")
    if args.fresh_only:
        raise SystemExit(0)
    board(extra, "drawings.png")
    board(cases, "controls.png")
    board(novel, "prior.png")
    with zipfile.ZipFile(run / "models.zip", "w", zipfile.ZIP_DEFLATED) as archive:
        for k in (*fresh, *extra, *cases, *novel):
            for name in ("scores.json", "result.glb"):
                archive.write(run / k / name, k + "/" + name)
