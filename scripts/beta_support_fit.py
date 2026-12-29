"""Render static aspect and local limb variants in the original eight Godot cameras."""

from pathlib import Path
import sys
import json
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_ground import (
    cohort,
    HOME,
    ROOT,
    sha,
    load_paint_mesh,
    godot,
    read,
    tile,
    score,
    excess,
    passes,
)
from private_studio.support_fit import supports, deform

OUT = HOME.parent / "support-fit"


def prepare():
    src = OUT / "source"
    src.mkdir(exist_ok=True, parents=True)
    rows = {}
    items = []
    for k, digest in cohort().items():
        job = HOME / "jobs" / k
        if (
            sha(job / "model.glb") != digest
            or sha(HOME / "review/source" / (k + ".glb")) != digest
        ):
            raise ValueError("Control changed")
        m = load_paint_mesh(job / "model.glb")
        groups = supports(m)
        if not groups:
            continue
        a, b, stats = deform(m, groups, job)
        rows[k] = stats
        for name, candidate in [("global", a), ("local", b)]:
            if candidate is None:
                continue
            tag = k + "-" + name
            path = src / (tag + ".glb")
            candidate.export(path)
            exported = load_paint_mesh(path)
            if (
                not np.array_equal(m.faces, exported.faces)
                or not np.allclose(m.visual.uv, exported.visual.uv)
                or not np.array_equal(
                    np.asarray(m.visual.material.baseColorTexture),
                    np.asarray(exported.visual.material.baseColorTexture),
                )
            ):
                raise ValueError("Topology or texture changed")
            items.append(dict(id=tag, unlit=True))
        print(k, stats.get("strength"), flush=True)
    (OUT / "sources.json").write_text(json.dumps(items))
    (OUT / "results.json").write_text(json.dumps(rows))
    godot(OUT, "render_beta.gd", [], False)


def audit():
    rows = json.loads((OUT / "results.json").read_text())
    board = Image.new("RGB", (800, 44 + 180 * len(rows)), "white")
    d = ImageDraw.Draw(board)
    d.rectangle((0, 0, 800, 44), fill="#173449")
    for j, label in enumerate(["Entrada", "Original", "Proporções", "Apoios"]):
        d.text(
            (100 + 200 * j, 22),
            label,
            font=ImageFont.truetype("arial.ttf", 18),
            fill="white",
            anchor="mm",
        )
    for i, (k, stats) in enumerate(rows.items()):
        frames = [read(HOME, k), read(HOME / "review", k)]
        for name in ["global", "local"]:
            if name == "local" and not stats.get("strength"):
                continue
            candidate = read(OUT, k + "-" + name)
            frames.append(candidate)
            pairs = []
            for v in range(8):
                images = [tile(im, v) for im in [*frames[:2], candidate]]
                pairs.append(
                    [
                        [*np.round(r, 6).tolist(), excess(images[0], image)]
                        for r, image in zip(score(images), images[1:], strict=True)
                    ]
                )
            stats[name] = dict(views=pairs, passes=passes(pairs))
            print(
                k,
                name,
                np.round(np.mean(pairs, axis=0)[1] - np.mean(pairs, axis=0)[0], 4),
                passes(pairs),
            )
        for j, im in enumerate(frames):
            pic = Image.fromarray(tile(im, 1)).resize(
                (180, 180), Image.Resampling.LANCZOS
            )
            board.paste(pic, (j * 200 + 10, i * 180 + 44), pic)
    board.save(OUT / "phone.png")
    (ROOT / "docs/experimentos/support-fit.json").write_text(
        json.dumps(rows, indent=2) + "\n"
    )


if __name__ == "__main__":
    prepare()
    audit()
