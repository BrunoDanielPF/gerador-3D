"""Compare accepted repairs against the unchanged source on a frozen cohort."""

import json
from PIL import ImageDraw, ImageFont
from beta_palette_line import HOME, ROOT, Image, np, update, godot, measure, views, read
from private_studio.paint import ANGLES, load_paint_mesh
from private_studio.paint_veto import candidates

OUT = HOME.parent / "paint-veto"


def replay():
    (OUT / "source").mkdir(parents=True, exist_ok=True)
    result = {}
    items = []
    for pack in sorted((HOME.parent / "paint-packs").glob("*/paint")):
        key = pack.parent.name
        job = HOME / "jobs" / key
        refs = {}
        for role in ANGLES:
            with Image.open(job / "references" / (role + ".png")) as im:
                refs[role] = np.array(im.convert("RGBA").resize((512, 512)))
        levels = json.loads((pack / "metadata.json").read_text(encoding="utf8"))[
            "paint_variant"
        ]["levels"]
        report = result[key] = []
        for i, (level, name) in enumerate(
            zip(levels, ["model.glb", "model-lod1.glb", "model-lod2.glb"], strict=True)
        ):
            mesh = load_paint_mesh(job / name)
            old = mesh.visual.material.baseColorTexture.convert("RGB")
            new = load_paint_mesh(pack / name).visual.material.baseColorTexture.convert(
                "RGB"
            )
            if level["approved"]:
                row, image = dict(winner="anchored"), new
            else:
                trial = candidates(mesh, refs, old, new, level["scores"])
                if not trial:
                    report.append(None)
                    continue
                row, image = trial
            report.append(row)
            if row["winner"] == "original":
                continue
            dst = OUT / key
            dst.mkdir(exist_ok=True)
            update(job, dst, name, np.asarray(old), image)
            for method, path in [("before", job), ("filled", pack), ("veto", dst)]:
                tag = f"{key}-{i}-{method}"
                (OUT / "source" / (tag + ".glb")).write_bytes(
                    (path / name).read_bytes()
                )
                items.append(dict(id=tag, unlit=True))
        print(key, [r and r["winner"] for r in report], flush=True)
        (OUT / "plan.json").write_text(json.dumps(result))
    (OUT / "sources.json").write_text(json.dumps(items))
    godot(OUT, "render_beta.gd", [], False)


def audit():
    report = json.loads((OUT / "plan.json").read_text())
    complete = [
        k
        for k, rows in report.items()
        if all(r and r["winner"] != "original" for r in rows)
    ]
    board = Image.new("RGB", (780, 46 + 240 * len(complete)), "#edf2f6")
    d = ImageDraw.Draw(board)
    d.rectangle((0, 0, 780, 46), fill="#15304a")
    for j, t in enumerate(["Original", "Preenchimento", "Seletiva"]):
        d.text(
            (130 + 260 * j, 23),
            t,
            fill="white",
            font=ImageFont.truetype("arial.ttf", 20),
            anchor="mm",
        )
    for k, rows in report.items():
        ref = views(read(HOME, k))
        for i, row in enumerate(rows):
            if not row or row["winner"] == "original":
                continue
            pics = [
                views(read(OUT, f"{k}-{i}-{kind}"))
                for kind in ("before", "filled", "veto")
            ]
            metrics = []
            for s, a, b, c in zip(ref, *pics, strict=True):
                x, y = measure(s, a, b), measure(s, a, c)
                metrics.append(
                    [x["original"][:2], x["anchored"][:2], y["anchored"][:2]]
                )
            m = np.asarray(metrics)
            row["godot"] = metrics
            print(
                k,
                i,
                np.round(m.mean(0).ravel(), 4),
                np.round((m[:, 2] - m[:, 0]).max(0), 4),
                flush=True,
            )
            if not i and k in complete:
                center = 166 + 240 * complete.index(k)
                for j, images in enumerate(pics):
                    im = Image.fromarray(images[1])
                    im = im.crop(im.getchannel("A").getbbox())
                    im.thumbnail((248, 230), Image.Resampling.LANCZOS)
                    board.paste(
                        im, (130 + 260 * j - im.width // 2, center - im.height // 2), im
                    )
    board.save(OUT / "phone.png")
    (ROOT / "docs/experimentos/paint-veto.json").write_text(
        json.dumps(report, indent=2) + "\n"
    )


if __name__ == "__main__":
    replay()
    audit()
