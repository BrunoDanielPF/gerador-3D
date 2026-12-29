"""Validate fallback recovery against baseline GLBs and eight matched Godot renders."""

import sys
import json
import shutil
import zipfile
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_material_strips import (
    KEYS,
    HOME,
    OUT,
    ROOT,
    sha,
    godot,
    read,
    score,
    tile,
    update,
    proposals,
    leakage,
)


def build(k, base, method, stem="model"):
    job = HOME / "jobs" / k
    out = base / k
    out.mkdir(exist_ok=True, parents=True)
    data = out / ("measure.json" if stem == "model" else stem + ".json")
    if data.exists():
        stats = json.loads(data.read_text())
        if stats["input"] != sha(job / (stem + ".glb")):
            raise ValueError("Original changed")
        return stats
    stats, variants = proposals(job, stem, palette=True)
    update(job, out, stem + ".glb", np.asarray(variants["original"]), variants[method])
    stats["input"] = sha(job / (stem + ".glb"))
    data.write_text(json.dumps(stats))
    return stats


def main(method):
    base = HOME.parent / (method + "-v1")
    src = base / "source"
    src.mkdir(exist_ok=True, parents=True)
    items = []
    results = {}
    for k in KEYS:
        stats = build(k, base, method)
        results[k] = dict(
            extra=stats["extra_surface"],
            filled=stats["extra_filled"],
            selected=stats["selected"],
            openings=stats["openings"] if method == "openings" else {},
        )
        shutil.copyfile(base / k / "model.glb", src / (k + ".glb"))
        items.append(dict(id=k, unlit=True))
    (base / "sources.json").write_text(json.dumps(items))
    godot(base, "render_beta.gd", [], False)
    for k in KEYS:
        ref = read(HOME, k)
        prev = read(OUT, k + "-anchored")
        now = read(base, k)
        if not np.array_equal(prev[:, :, 3], now[:, :, 3]):
            raise ValueError("Silhouette drift")
        rows = []
        for i in range(8):
            images = [tile(frame, i) for frame in [ref, prev, now]]
            pair = score(images)
            rows.append(
                [
                    [*np.round(m[1:], 6).tolist(), *leakage(images[0], img)]
                    for m, img in zip(pair, images[1:], strict=True)
                ]
            )
        results[k]["godot"] = rows
        if results[k]["filled"] > 1000:
            board = Image.new("RGB", (810, 48 + 8 * 210), "white")
            d = ImageDraw.Draw(board)
            d.rectangle((0, 0, 810, 48), fill="#152c42")
            for j, title in enumerate(
                [
                    "Entrada",
                    "Anterior",
                    "Paleta" if method == "palette" else "Aberturas",
                ]
            ):
                d.text(
                    (135 + 270 * j, 24),
                    title,
                    font=ImageFont.load_default(20),
                    fill="white",
                    anchor="mm",
                )
                for i in range(8):
                    pic = Image.fromarray(tile([ref, prev, now][j], i))
                    pic = pic.crop(pic.getchannel("A").getbbox())
                    pic.thumbnail((260, 202), Image.Resampling.LANCZOS)
                    board.paste(
                        pic,
                        (
                            270 * j + 135 - pic.width // 2,
                            48 + i * 210 + 105 - pic.height // 2,
                        ),
                        pic,
                    )
            board.save(base / k / "comparison.png")
    (ROOT / ("docs/experimentos/" + method + ".json")).write_text(
        json.dumps(results, indent=2) + "\n"
    )


def verify_bundle():
    from private_studio.paint_package import build_variant, read_verified_export

    key = "publictransport__Bicycle"
    src = HOME / "jobs" / key
    dest = HOME.parent / "trial-bicycle"
    if not dest.exists():
        shutil.copytree(src, dest)
    for name in ("paint", "openings"):
        if not (dest / name).exists() and not build_variant(
            dest, openings=name == "openings"
        ):
            raise ValueError(name)
    original = read_verified_export(src)
    candidate = dest / "openings"
    report = read_verified_export(candidate)["paint_variant"]
    if sha(src / "model.glb") != sha(dest / "model.glb") or sha(
        candidate / "model.glb"
    ) != sha(HOME.parent / "openings-v1" / key / "model.glb"):
        raise ValueError("Preview and bundle disagree")
    with zipfile.ZipFile(candidate / "godot-asset.zip") as bundle:
        for row in original["lods"]:
            file = row["file"]
            if bundle.read(file) != (candidate / file).read_bytes():
                raise ValueError("Wrong LOD")
    godot(candidate, "check_beta.gd", ["static"])
    summary = []
    for row in report["levels"]:
        summary.append(
            dict(
                extra=row["extra_filled"],
                scores={
                    k: np.mean(row["scores"][k], axis=0).round(6).tolist()
                    for k in ("original", "anchored", "openings")
                },
            )
        )
    data = dict(id=key, approved=report["approved"], levels=summary)
    (ROOT / "docs/experimentos/openings-package.json").write_text(
        json.dumps(data, indent=2) + "\n"
    )


if __name__ == "__main__":
    main("palette")
    main("openings")
    verify_bundle()
