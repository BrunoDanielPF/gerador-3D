"""Compare floor repair on static meshes, keeping the original beta cohort intact."""

from pathlib import Path
import sys
import json
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from private_studio.ground import propose, geometry
from private_studio.paint import proposals
from private_studio.paint_package import update
from app.asset_attributes import load_paint_mesh
from scripts.beta_manifest import HOME, ROOT, sha
from scripts.beta_wheel_review import godot
from scripts.check_silhouette import read, tile, score

OUT = HOME.parent / "ground"


def cohort():
    rows = {}
    for path in (ROOT / "docs/experimentos").glob("beta-*.json"):
        if path.stem != "beta-piloto" and (
            not path.stem.split("-")[-1].isdigit() or int(path.stem.split("-")[-1]) > 44
        ):
            continue
        raw = json.loads(path.read_text(encoding="utf-8-sig"))
        if isinstance(raw, dict):
            for k, item in raw.items():
                if isinstance(item, dict) and "review" in item and "result" in item:
                    rows[k] = item["result"]["model_sha256"]
    if len(rows) != 44:
        raise ValueError("Incomplete development cohort")
    return rows


def prepare():
    src = OUT / "source"
    src.mkdir(exist_ok=True, parents=True)
    cases = []
    results = {}
    for k, digest in sorted(cohort().items()):
        folder = HOME / "jobs" / k
        if sha(folder / "model.glb") != digest:
            raise ValueError("Control changed")
        results[k] = {}
        for i, stem in enumerate(["model", "model-lod1", "model-lod2"]):
            path = folder / (stem + ".glb")
            mesh = load_paint_mesh(path)
            try:
                result = propose(mesh)
            except ValueError as error:
                if str(error) != "Invalid solid":
                    raise
                results[k][stem] = "invalid"
                continue
            if result is None:
                results[k][stem] = None
                continue
            revised, stats = result
            tag = k + "-" + stem
            new = src / (tag + ".glb")
            revised.export(new)
            exported = load_paint_mesh(new)
            if not geometry(exported).is_volume or not np.array_equal(
                np.asarray(mesh.visual.material.baseColorTexture),
                np.asarray(exported.visual.material.baseColorTexture),
            ):
                raise ValueError("Invalid export")
            (src / (tag + "-before.glb")).write_bytes(path.read_bytes())
            cases.extend(
                [dict(id=tag, unlit=True), dict(id=tag + "-before", unlit=True)]
            )
            paint, variants = proposals(folder, stem)
            if paint:
                stats["paint_selected"] = paint["selected"]
                for suffix, source in [("-fill", path), ("-combined", new)]:
                    name = tag + suffix + ".glb"
                    stage = OUT / "stage"
                    stage.mkdir(exist_ok=True)
                    (stage / name).write_bytes(source.read_bytes())
                    update(
                        stage,
                        src,
                        name,
                        np.asarray(variants["original"]),
                        variants["anchored"],
                    )
                    cases.append(dict(id=tag + suffix, unlit=True))
            results[k][stem] = stats
            print(tag, stats, flush=True)
    print("Cases", len(results), flush=True)
    (OUT / "results.json").write_text(json.dumps(results))
    (OUT / "sources.json").write_text(json.dumps(cases))
    if cases:
        godot(OUT, "render_beta.gd", [], False)


def excess(ref, image):
    # Normalized to the source area. Ignore the 3-pixel band around edges.
    a = ref[:, :, 3] > 127
    b = image[:, :, 3] > 127
    far = cv2.distanceTransform((~a).astype("uint8"), cv2.DIST_L2, 5) > 3
    return round(float((b & far).sum() / a.sum()), 6)


def passes(rows):
    values = np.asarray(rows, float)
    if values.shape not in ((8, 2, 4), (8, 4, 4)) or not np.isfinite(values).all():
        return False
    diff = values[:, -1] - values[:, 0]
    return bool(
        (diff[:, 0] >= 0).all() and (diff[:, 1:] <= 0).all() and diff[:, 0].mean() > 0
    )


def audit():
    results = json.loads((OUT / "results.json").read_text())
    for k, levels in results.items():
        for stem, stats in levels.items():
            if not isinstance(stats, dict):
                continue
            tag = k + "-" + stem
            frames = [read(HOME, k), read(OUT, tag + "-before"), read(OUT, tag)]
            rows = []
            labels = ["Entrada", "Original", "Corte da base"]
            if "paint_selected" in stats:
                frames += [read(OUT, tag + "-fill"), read(OUT, tag + "-combined")]
                labels += ["Só pintura", "Corte e pintura"]
            board = Image.new("RGB", (220 * len(labels), 44 + 205 * 8), "white")
            draw = ImageDraw.Draw(board)
            draw.rectangle((0, 0, board.width, 44), fill="#173449")
            for i, title in enumerate(labels):
                draw.text(
                    (110 + 220 * i, 22),
                    title,
                    fill="white",
                    anchor="mm",
                    font=ImageFont.load_default(19),
                )
            for j in range(8):
                views = [tile(im, j) for im in frames]
                pair = score(views[:3])
                if len(views) == 5:
                    for a, b in zip(views[1:3], views[3:], strict=True):
                        if not np.array_equal(a[:, :, 3], b[:, :, 3]):
                            raise ValueError("Silhouette changed during painting")
                    pair += score([views[0], *views[3:]])
                rows.append(
                    [
                        [*np.round(v, 6).tolist(), excess(views[0], im)]
                        for v, im in zip(pair, views[1:], strict=True)
                    ]
                )
                for i, view in enumerate(views):
                    pic = Image.fromarray(view).resize(
                        (205, 205), Image.Resampling.LANCZOS
                    )
                    board.paste(pic, (7 + 220 * i, 44 + 205 * j), pic)
            board.save(OUT / (tag + ".png"))
            mobile = Image.new("RGB", (660, 864))
            for i, x in enumerate([0, 1, len(labels) - 1]):
                mobile.paste(board.crop((x * 220, 0, x * 220 + 220, 864)), (220 * i, 0))
            mobile.save(OUT / (tag + "-phone.png"))
            stats["views"] = rows
            stats["passes"] = passes(rows)
            print(tag, np.array(rows).mean(0).round(5).tolist())
    (ROOT / "docs/experimentos/ground.json").write_text(
        json.dumps(results, indent=2) + "\n"
    )


if __name__ == "__main__":
    prepare()
    audit()
