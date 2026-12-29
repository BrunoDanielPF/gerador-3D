"""Compare the studio paint with spatial consensus in residual gaps."""

from pathlib import Path
import sys
import json
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_palette_line import (
    OUT as BASE,
    HOME,
    ROOT,
    read,
    views,
    update,
    measure,
    godot,
)
from private_studio.paint import proposals, recorded_paint_masks

OUT = BASE.parent / "residual"
KEYS = [
    "survival__Pan",
    "cutemonsters__Yeti",
    "rpgcharacters__Monk",
    "animatedfish__Dolphin",
    "cars__Taxi",
]


def prepare():
    src = OUT / "source"
    src.mkdir(exist_ok=True, parents=True)
    items = []
    report = {}
    for k in KEYS:
        job = HOME / "jobs" / k

        report[k] = []
        for i, stem in enumerate(["model", "model-lod1", "model-lod2"]):
            stats, options = proposals(job, stem, residual=True)
            method = "anchored"
            if (
                np.mean(stats["scores"][method], 0)[0]
                >= np.mean(stats["scores"]["original"], 0)[0]
            ):
                raise ValueError("Expected the studio anchored variant")
            old = np.asarray(options["original"])
            with Image.open(
                job / "diagnostics" / (stem + "-conflicts.png")
            ) as diagnostic:
                seen, missing, protected = recorded_paint_masks(
                    np.asarray(diagnostic.convert("RGB"))
                )
            im = np.asarray(options["residual"])
            count = int((im != np.asarray(options[method])).any(2).sum())
            if (
                (im != np.asarray(options[method])).any(2)
                & (seen | protected | ~missing)
            ).any():
                raise ValueError("Observed pixels changed")
            report[k].append(dict(method=method, changed=count))
            for label, atlas in [
                ("studio", options[method]),
                ("local", Image.fromarray(im)),
            ]:
                stage = OUT / k / label
                stage.mkdir(exist_ok=True, parents=True)
                update(job, stage, stem + ".glb", old, atlas)
                tag = f"{k}-{i}-{label}"
                (src / (tag + ".glb")).write_bytes(
                    (stage / (stem + ".glb")).read_bytes()
                )
                items.append(dict(id=tag, unlit=True))
            print(k, stem, method, flush=True)
    (OUT / "sources.json").write_text(json.dumps(items))
    (OUT / "plan.json").write_text(json.dumps(report))
    godot(OUT, "render_beta.gd", [], False)


def audit():
    report = json.loads((OUT / "plan.json").read_text())
    board = Image.new("RGB", (840, 48 + 314 * len(KEYS)), "white")
    d = ImageDraw.Draw(board)
    d.rectangle((0, 0, 840, 48), fill="#173449")
    for j, t in enumerate(["Referência", "Original", "Estúdio", "Local"]):
        d.text(
            (105 + 210 * j, 24),
            t,
            anchor="mm",
            fill="white",
            font=ImageFont.truetype("arial.ttf", 22),
        )
    for n, k in enumerate(KEYS):
        ref = views(read(HOME, k))
        orig = views(read(HOME / "review", k))
        for i, row in enumerate(report[k]):
            before, after = [
                views(read(OUT, f"{k}-{i}-{method}")) for method in ("studio", "local")
            ]
            row["scores"] = [
                measure(a, b, c) for a, b, c in zip(ref, before, after, strict=True)
            ]
            delta = np.array(
                [np.subtract(v["anchored"], v["original"])[:2] for v in row["scores"]]
            )
            print(k, i, delta.mean(0), delta.max(0))
            if i:
                continue
            for j, frames in enumerate([ref, orig, before, after]):
                pic = Image.fromarray(frames[1])
                pic = pic.crop(pic.getchannel("A").getbbox())
                pic.thumbnail((204, 304), Image.Resampling.LANCZOS)
                board.paste(
                    pic,
                    (105 + 210 * j - pic.width // 2, 206 + 314 * n - pic.height // 2),
                    pic,
                )
    board.save(OUT / "phone.png")
    (ROOT / "docs/experimentos/residual.json").write_text(
        json.dumps(report, indent=2) + "\n"
    )


def poles():
    """Expose gaps invisible from the eight slightly elevated reference cameras."""
    base = OUT / "poles"
    src = base / "source"
    src.mkdir(exist_ok=True, parents=True)
    items = []
    for k in KEYS:
        for label, folder in [
            ("raw", HOME / "jobs" / k),
            ("studio", OUT / k / "studio"),
            ("local", OUT / k / "local"),
        ]:
            tag = k + "-" + label
            (src / (tag + ".glb")).write_bytes((folder / "model.glb").read_bytes())
            items.append(dict(id=tag, unlit=True, slope=-1.6))
    (base / "sources.json").write_text(json.dumps(items))
    godot(base, "render_beta.gd", [], False)
    board = Image.new("RGB", (720, 50 + 232 * len(KEYS)), "#eff3f7")
    draw = ImageDraw.Draw(board)
    draw.rectangle((0, 0, 720, 50), fill="#193247")
    for col, (label, title) in enumerate(
        [("raw", "Original"), ("studio", "Estúdio"), ("local", "Correção local")]
    ):
        draw.text(
            (120 + 240 * col, 25),
            title,
            font=ImageFont.truetype("arial.ttf", 21),
            fill="white",
            anchor="mm",
        )
        for row, k in enumerate(KEYS):
            pic = Image.fromarray(views(read(base, k + "-" + label))[1])
            pic = pic.crop(pic.getchannel("A").getbbox())
            pic.thumbnail((230, 222), Image.Resampling.LANCZOS)
            board.paste(
                pic,
                (120 + 240 * col - pic.width // 2, 166 + 232 * row - pic.height // 2),
                pic,
            )
    board.save(base / "phone.png")


if __name__ == "__main__":
    prepare()
    audit()
    poles()
