"""Separate reprojection gains from support fitting in Godot."""

from pathlib import Path
import sys
import json
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_ground import (
    HOME,
    ROOT,
    load_paint_mesh,
    godot,
    read,
    tile,
    score,
    excess,
    passes,
)
from scripts.beta_support_fit import OUT
from private_studio.silhouette import bake
from app.asset_attributes import replace_base_color_texture

BASE = HOME.parent / "support-paint"


def prepare():
    rows = json.loads((OUT / "results.json").read_text())
    items = []
    src = BASE / "source"
    src.mkdir(parents=True, exist_ok=True)
    for k, data in rows.items():
        folder = HOME / "jobs" / k
        coverage = {}
        for method, path in [
            ("control", folder / "model.glb"),
            ("global", OUT / "source" / (k + "-global.glb")),
            ("local", OUT / "source" / (k + "-local.glb")),
        ]:
            if method == "local" and not data.get("strength"):
                continue
            mesh = load_paint_mesh(path)
            tag = k + "-" + method
            painted, coverage[method] = bake(mesh, folder)
            dest = src / (tag + ".glb")
            replace_base_color_texture(path,dest,painted.visual.material.baseColorTexture)
            check = load_paint_mesh(dest)
            if (
                not np.array_equal(mesh.faces, check.faces)
                or not np.allclose(mesh.vertices, check.vertices)
                or not np.allclose(mesh.visual.uv, check.visual.uv)
            ):
                raise ValueError("Geometry changed")
            items.append(dict(id=tag, unlit=True))
        print(k, coverage, flush=True)
        data["coverage"] = coverage
    (BASE / "sources.json").write_text(json.dumps(items))
    (BASE / "results.json").write_text(json.dumps(rows))
    godot(BASE, "render_beta.gd", [], False)


def prior_errors(ref, original, paint):
    from private_studio.paint import FALLBACK

    valid = (ref[:, :, 3] > 245) & (original[:, :, 3] > 245)
    # Approximate the original brown fallback on rendered pixels. This mask
    # must not follow the new paint or move between the two comparisons.
    old = original[valid, :3].astype("int16")
    target = ref[valid, :3].astype("int16")
    failed = (np.abs(old - FALLBACK).max(1) <= 5) & (
        np.abs(target - FALLBACK).max(1) > 32
    )
    if not failed.any():
        return [0, None, None]
    new = paint[valid, :3].astype("int16")
    return [
        int(failed.sum()),
        *[
            round(float(np.abs(rgb[failed] - target[failed]).mean()), 5)
            for rgb in (old, new)
        ],
    ]


def audit():
    rows = json.loads((BASE / "results.json").read_text())
    board = Image.new("RGB", (800, 44 + 180 * len(rows)), "white")
    d = ImageDraw.Draw(board)
    d.rectangle((0, 0, 800, 44), fill="#173449")
    for j, label in enumerate(
        ["Entrada", "Original", "Só pintura", "Apoios + pintura"]
    ):
        d.text(
            (100 + 200 * j, 22),
            label,
            font=ImageFont.truetype("arial.ttf", 18),
            fill="white",
            anchor="mm",
        )
    for i, (k, data) in enumerate(rows.items()):
        ref = read(HOME, k)
        original = read(HOME / "review", k)
        images = [ref, original]
        for method in data["coverage"]:
            candidate = read(BASE, k + "-" + method)
            before = original if method == "control" else read(OUT, k + "-" + method)
            if not np.array_equal(before[:, :, 3], candidate[:, :, 3]):
                raise ValueError("Silhouette changed")
            if method == "control":
                data["prior_errors"] = prior_errors(ref, original, candidate)
            if method != "global":
                images.append(candidate)
            pairs = []
            for v in range(8):
                frames = [tile(im, v) for im in [ref, original, candidate]]
                pairs.append(
                    [
                        [*np.round(r, 6).tolist(), excess(frames[0], im)]
                        for r, im in zip(score(frames), frames[1:], strict=True)
                    ]
                )
            data[method] = dict(views=pairs, passes=passes(pairs))
            print(
                k,
                method,
                np.diff(np.mean(pairs, axis=0), axis=0).round(4),
                passes(pairs),
            )
        for j, im in enumerate(images):
            pic = Image.fromarray(tile(im, 1)).resize(
                (180, 180), Image.Resampling.LANCZOS
            )
            board.paste(pic, (j * 200 + 10, i * 180 + 44), pic)
    board.save(BASE / "phone.png")
    (ROOT / "docs/experimentos/support-paint.json").write_text(
        json.dumps(rows, indent=2) + "\n"
    )


if __name__ == "__main__":
    prepare()
    audit()
