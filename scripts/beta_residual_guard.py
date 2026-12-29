"""Cross-check each local repair with all eight source palettes."""

import json
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from beta_residual import OUT, KEYS, HOME, ROOT, read, views, measure, update, godot
from private_studio.paint import ANGLES
from private_studio.paint_package import image_and_buffer
from private_studio.residual import palette_guard

BASE = OUT / "guard"


def run():
    src = BASE / "source"
    src.mkdir(parents=True, exist_ok=True)
    report = {}
    items = []
    for key in KEYS:
        job = HOME / "jobs" / key
        refs = {}
        for role in ANGLES:
            with Image.open(job / "references" / (role + ".png")) as im:
                refs[role] = np.asarray(im.convert("RGBA"))
        report[key] = []
        for i, stem in enumerate(["model", "model-lod1", "model-lod2"]):
            name = stem + ".glb"
            raw, a, b = [
                image_and_buffer(folder / name)[0]
                for folder in [job, OUT / key / "studio", OUT / key / "local"]
            ]
            result = palette_guard(raw, a, b, refs)
            count = int((a != result).any(2).sum())
            report[key].append(dict(changed=count))
            if not count:
                continue
            stage = BASE / key
            stage.mkdir(exist_ok=True)
            update(job, stage, name, raw, Image.fromarray(result))
            tag = f"{key}-{i}"
            (src / (tag + ".glb")).write_bytes((stage / name).read_bytes())
            items.append(dict(id=tag, unlit=True))
    (BASE / "sources.json").write_text(json.dumps(items))
    if items:
        godot(BASE, "render_beta.gd", [], False)
    for key, levels in report.items():
        ref = views(read(HOME, key))
        for i, row in enumerate(levels):
            if not row["changed"]:
                continue
            before = views(read(OUT, f"{key}-{i}-studio"))
            after = views(read(BASE, f"{key}-{i}"))
            scores = [
                measure(a, b, c) for a, b, c in zip(ref, before, after, strict=True)
            ]
            delta = np.array(
                [np.subtract(s["anchored"], s["original"])[:2] for s in scores]
            )
            row.update(
                scores=scores, mean=delta.mean(0).tolist(), worst=delta.max(0).tolist()
            )
            print(key, i, row["changed"], row["mean"], row["worst"])
    (ROOT / "docs/experimentos/residual-guard.json").write_text(
        json.dumps(report, indent=2) + "\n"
    )


def preview():
    report = json.loads((ROOT / "docs/experimentos/residual-guard.json").read_text())
    board = Image.new("RGB", (720, 46 + 228 * len(KEYS)), "#eef3f6")
    d = ImageDraw.Draw(board)
    d.rectangle((0, 0, 720, 46), fill="#15304a")
    for j, title in enumerate(["Original", "Estúdio", "Com proteção"]):
        d.text(
            (120 + 240 * j, 23),
            title,
            anchor="mm",
            font=ImageFont.truetype("arial.ttf", 21),
            fill="white",
        )
    for row, key in enumerate(KEYS):
        original = views(read(HOME / "review", key))
        studio = views(read(OUT, f"{key}-0-studio"))
        final = views(read(BASE, f"{key}-0")) if report[key][0]["changed"] else studio
        for col, frames in enumerate([original, studio, final]):
            pic = Image.fromarray(frames[1])
            pic = pic.crop(pic.getchannel("A").getbbox())
            pic.thumbnail((230, 220), Image.Resampling.LANCZOS)
            board.paste(
                pic,
                (120 + 240 * col - pic.width // 2, 160 + 228 * row - pic.height // 2),
                pic,
            )
    board.save(BASE / "phone.png")


if __name__ == "__main__":
    run()
    preview()
