"""LOD transition audit on fixed candidates, independent original controls in Godot."""

import sys
import json
from pathlib import Path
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
from scripts.beta_support_paint import BASE
from private_studio.support_lod import guarded_transfer, PaintTransfer

OUT = HOME.parent / "support-lod"


def choose(info):
    return max(
        ("global", "local"),
        key=lambda m: (info[m]["passes"], np.mean(info[m]["views"], axis=0)[1, 0]),
    )


def prepare():
    src = OUT / "source"
    src.mkdir(parents=True, exist_ok=True)
    cases = []
    records = {}
    for k, info in json.loads(
        (ROOT / "docs/experimentos/support-paint.json").read_text()
    ).items():
        method = choose(info)
        job = HOME / "jobs" / k
        base = load_paint_mesh(job / "model.glb")
        adjusted = load_paint_mesh(BASE / "source" / (k + "-" + method + ".glb"))
        global_mesh = load_paint_mesh(BASE / "source" / (k + "-global.glb"))
        transfer = PaintTransfer(adjusted)
        records[k] = dict(method=method, main_pass=info[method]["passes"], levels={})
        for i in (1, 2):
            tag = k + "-" + str(i)
            original = job / f"model-lod{i}.glb"
            target = load_paint_mesh(original)
            try:
                revised, strength = guarded_transfer(
                    base, global_mesh, adjusted, target
                )
                distance = transfer.apply(revised)
            except ValueError as e:
                records[k]["levels"][i] = dict(error=str(e))
                print(tag, str(e), flush=True)
                continue
            path = src / (tag + ".glb")
            revised.export(path)
            copy = load_paint_mesh(path)
            if (
                not np.array_equal(copy.faces, target.faces)
                or not np.allclose(copy.visual.uv, target.visual.uv)
                or not np.array_equal(
                    np.asarray(copy.visual.material.baseColorTexture),
                    np.asarray(revised.visual.material.baseColorTexture),
                )
            ):
                raise ValueError("Changed layout")
            (src / (tag + "-before.glb")).write_bytes(original.read_bytes())
            cases.extend(
                [dict(id=tag, unlit=True), dict(id=tag + "-before", unlit=True)]
            )
            records[k]["levels"][i] = dict(distance99=distance, strength=strength)
            print(tag, distance, flush=True)
    (OUT / "sources.json").write_text(json.dumps(cases))
    (OUT / "results.json").write_text(json.dumps(records))
    godot(OUT, "render_beta.gd", [], False)


def audit():
    rows = json.loads((OUT / "results.json").read_text())
    board = Image.new("RGB", (800, 44 + 160 * len(rows)), "white")
    draw = ImageDraw.Draw(board)
    draw.rectangle((0, 0, 800, 44), fill="#173449")
    for i, title in enumerate(
        ["Original leve", "Principal novo", "Intermediário", "Leve novo"]
    ):
        draw.text(
            (100 + 200 * i, 22),
            title,
            font=ImageFont.truetype("arial.ttf", 18),
            anchor="mm",
            fill="white",
        )
    for row, (k, r) in enumerate(rows.items()):
        ref = read(HOME, k)
        original = read(HOME / "review", k)
        main = read(BASE, k + "-" + r["method"])
        for i, level in r["levels"].items():
            if "error" in level:
                continue
            tag = k + "-" + i
            old = read(OUT, tag + "-before")
            new = read(OUT, tag)
            columns = [(int(i) + 1, new)]
            if i == "2":
                columns.extend([(0, old), (1, main)])
            for col, frame in columns:
                pic = Image.fromarray(tile(frame, 1))
                pic = pic.crop(pic.getchannel("A").getbbox())
                pic.thumbnail((190, 152), Image.Resampling.LANCZOS)
                board.paste(
                    pic,
                    (
                        100 + 200 * col - pic.width // 2,
                        124 + 160 * row - pic.height // 2,
                    ),
                    pic,
                )
            pairs = []
            transitions = []
            for v in range(8):
                a, b, c, d, e = [
                    tile(img, v) for img in [ref, old, new, original, main]
                ]
                pairs.append(
                    [
                        [*np.round(x, 6).tolist(), excess(a, img)]
                        for x, img in zip(score([a, b, c]), [b, c], strict=True)
                    ]
                )
                transitions.append(
                    [
                        np.round(score([x, y, y])[0], 6).tolist()
                        for x, y in [(d, b), (e, c)]
                    ]
                )
            level.update(views=pairs, passes=passes(pairs), transitions=transitions)
            print(
                tag,
                level["passes"],
                np.mean(pairs, axis=0)[:, 0:2].round(3).tolist(),
                np.mean(transitions, axis=0)[:, 1].round(3),
            )
    board.save(OUT / "phone.png")
    (ROOT / "docs/experimentos/support-lod.json").write_text(
        json.dumps(rows, indent=2) + "\n"
    )


if __name__ == "__main__":
    prepare()
    audit()
