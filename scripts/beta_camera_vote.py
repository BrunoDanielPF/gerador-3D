"""Compare texture-only regeneration against a clay control on the same mesh."""

import sys
import json
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_hidden_color import (
    HOME,
    ROOT,
    read,
    tile,
    measure,
    godot,
    update,
    image_and_buffer,
    load_paint_mesh,
    bake,
    sha,
)
from private_studio.silhouette import align
from private_studio.hidden_color import supported_color, reject_isolated_dark

KEYS = [
    "cutemonsters__Skull",
    "cutemonsters__Ghost",
    "cutemonsters__Cyclops",
    "animatedmen__Male_Casual",
    "farmanimal__Zebra",
    "cars__Taxi",
    "survival__Backpack",
    "ships__CruiseShip",
]
OUT = HOME.parent / "camera-vote"


def prepare(only=None):
    src = OUT / "source"
    src.mkdir(parents=True, exist_ok=True)
    items = []
    for k in KEYS:
        job = HOME / "jobs" / k
        model = job / "model.glb"
        if sha(model) != sha(HOME / "review/source" / (k + ".glb")):
            raise ValueError("Changed control")
        old = image_and_buffer(model)[0]
        mesh = load_paint_mesh(model)
        for name, combine in [
            ("clay", None),
            ("nearest", None),
            ("four", None),
            ("vote", supported_color),
            ("filter", reject_isolated_dark),
        ]:
            if only and name != only:
                continue
            stage = OUT / k / name
            stage.mkdir(exist_ok=True, parents=True)
            if name == "clay":
                image = Image.new("RGB", old.shape[:2][::-1], (175, 175, 175))
            else:
                views = None
                if name == "four":
                    views = {
                        role: entry
                        for role, entry in align(mesh, job, 512).items()
                        if "_" not in role
                    }
                    assert len(views) == 4
                image = bake(mesh, job, combine=combine, registered=views)[
                    0
                ].visual.material.baseColorTexture
            update(job, stage, "model.glb", old, image)
            tag = k + "-" + name
            (src / (tag + ".glb")).write_bytes((stage / "model.glb").read_bytes())
            items.append(dict(id=tag, unlit=name != "clay"))
        print(k, flush=True)
    (OUT / "sources.json").write_text(json.dumps(items))
    godot(OUT, "render_beta.gd", [], False)


def eye_band(image):
    """Measure duplicate dark runs on the skull, without affecting generation."""
    from scipy.ndimage import binary_closing

    band = image[315:400]
    dark = (band[:, :, :3].mean(2) < 55) & (band[:, :, 3] > 180)
    merged = binary_closing(dark, structure=np.ones((1, 7), bool))
    runs = []
    for row in merged:
        starts, ends = (
            np.flatnonzero(np.diff(np.r_[False, row, False])).reshape(-1, 2).T
        )
        runs.append(int(np.sum(ends - starts >= 12)))
    return {"median_runs": float(np.median(runs)), "dark_pixels": int(dark.sum())}


def camera_usage():
    report = ROOT / "docs/experimentos/camera-usage.json"
    # Retain the same cohort even if the jobs were copied in another order.
    cohort = json.loads(report.read_text(encoding="utf8"))
    cases = {}
    for key in cohort:
        data = json.loads(
            (HOME / "jobs" / key / "metadata.json").read_text(encoding="utf8")
        )
        lod = data["lods"][0]
        cases[key] = dict(
            initial=data["texture_reference_count"],
            diagonal=lod["diagonal_paint"]["applied"],
            regional=lod["regional_projection"]["selected"],
        )
    if cases != cohort or len(cases) != 57:
        raise ValueError("Camera cohort changed")


def audit():
    camera_usage()
    rows = {}
    board = Image.new("RGB", (1330, 50 + 185 * (len(KEYS) + 2)), "white")
    draw = ImageDraw.Draw(board)
    draw.rectangle((0, 0, 1330, 49), fill="#173449")
    for j, title in enumerate(
        [
            "Referência",
            "Volume",
            "Original",
            "4 vistas",
            "8 vistas",
            "Votação",
            "Filtro",
        ]
    ):
        draw.text(
            (95 + 190 * j, 25),
            title,
            font=ImageFont.truetype("arial.ttf", 22),
            anchor="mm",
            fill="white",
        )
    line = 0
    for k in KEYS:
        ref, orig = read(HOME, k), read(HOME / "review", k)
        clay, four, base, vote, filtered = [
            read(OUT, k + "-" + name)
            for name in ("clay", "four", "nearest", "vote", "filter")
        ]
        if any(
            not np.array_equal(im[:, :, 3], orig[:, :, 3])
            for im in (clay, four, base, vote, filtered)
        ):
            raise ValueError("Silhouette changed")
        if k == KEYS[0]:
            bands = {
                str(i): [
                    eye_band(tile(im, i))
                    for im in (ref, orig, four, base, vote, filtered)
                ]
                for i in (0, 1, 2, 6, 7)
            }
            (ROOT / "docs/experimentos/skull-band.json").write_text(
                json.dumps(bands, indent=2) + "\n"
            )
            print(bands)
        rows[k] = []
        for i in range(8):
            r, o, q, b, v, f = [
                tile(im, i) for im in (ref, orig, four, base, vote, filtered)
            ]
            m = measure(r, b, v)
            rows[k].append(
                dict(
                    input=measure(r, o, b)["original"],
                    four=measure(r, q, b)["original"],
                    nearest=m["original"],
                    vote=m["anchored"],
                    filtered=measure(r, b, f)["anchored"],
                )
            )
        print(
            k,
            np.array(
                [
                    [
                        row[t][:2]
                        for t in ("input", "four", "nearest", "vote", "filtered")
                    ]
                    for row in rows[k]
                ]
            )
            .mean(0)
            .round(4),
        )
        for i in [0, 1, 2] if k == KEYS[0] else [1]:
            for j, im in enumerate((ref, clay, orig, four, base, vote, filtered)):
                pic = Image.fromarray(tile(im, i))
                pic = pic.crop(pic.getchannel("A").getbbox())
                pic.thumbnail((182, 178), Image.Resampling.LANCZOS)
                board.paste(
                    pic,
                    (95 + 190 * j - pic.width // 2, 142 + line * 185 - pic.height // 2),
                    pic,
                )
            line += 1
    board.save(OUT / "all.png")
    mobile = Image.new("RGB", (760, board.height), "white")
    for col, src in enumerate([0, 1, 2, 6]):
        mobile.paste(
            board.crop((src * 190, 0, (src + 1) * 190, board.height)), (col * 190, 0)
        )
    mobile.save(OUT / "phone.png")
    mobile.crop((0, 0, 760, 605)).save(OUT / "detail.png")
    board.crop((0, 0, 1330, 605)).save(OUT / "skull.png")
    (ROOT / "docs/experimentos/camera-vote.json").write_text(
        json.dumps(rows, indent=2) + "\n"
    )


if __name__ == "__main__":
    prepare()
    audit()
