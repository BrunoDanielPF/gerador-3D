"""Validate the selected width/height mix in motion and at every game LOD."""

import json
import zipfile
from PIL import Image, ImageDraw, ImageFont
import numpy as np
from beta_chassis_search import BASE, SOURCES, TREAD, ROOT, godot, ROLES
from beta_chassis_review import normalized, framing, compare
from private_studio.chassis_fit import transform

OUT = BASE / "motion"


def stage(choices):
    (OUT / "source").mkdir(parents=True, exist_ok=True)
    items = []
    for k, row in choices.items():
        if not row.get("choice"):
            continue
        label = row["choice"]
        rig = k if k in ["cat", "capy"] else "car"
        pack = OUT / k / rig
        pack.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(pack / "godot-asset.zip", "w") as z:
            for i in range(3):
                before = TREAD / k / "pack" / f"motion-{i}.glb"
                sub = "levels" if label in ("44", "22") else "search"
                tag = {"44": "full", "22": "half"}.get(label, label)
                trial = BASE.parent / sub / "source" / f"{k}-{i}-{tag}.glb"
                z.write(trial, before.name)
                for method, f in [("before", before), ("fit", trial)]:
                    name = f"{k}-{i}-{method}"
                    (OUT / "source" / (name + ".glb")).write_bytes(f.read_bytes())
                    if i or method == "fit":
                        items.append(dict(id=name, motion=True, unlit=True))
        godot(pack.parent, "check_package_motion.gd", [rig])
        plan = json.loads((BASE.parent / "plan.json").read_text())[k]
        scale = 1 + (np.array(plan["scale"]) - 1) * np.array(list(map(int, label))) / 4
        for i in range(3):
            a, b = [
                json.loads((p / f"poses-{i}.json").read_text())
                for p in [TREAD / k / "after" / rig, pack]
            ]
            if len(a) != 33 or len(b) != 33:
                raise ValueError("Missing poses")
            for x, y in zip(a, b, strict=True):
                if set(x) != set(y):
                    raise ValueError("Bone mismatch")
                for bone, pose in x.items():
                    expected = transform(pose[3], scale, plan["roof"])
                    if not np.allclose(
                        y[bone][3], expected, atol=1e-6
                    ) or not np.allclose(y[bone][:3], pose[:3], atol=1e-6):
                        raise ValueError("Pose drift")
    (OUT / "sources.json").write_text(json.dumps(items))
    godot(OUT, "render_beta.gd", [], False)


def audit(choices):
    selected = [k for k in choices if choices[k].get("choice")]
    frames = [
        Image.new("RGB", (750, 48 + 412 * len(selected)), "#edf2f6") for _ in range(24)
    ]
    report = {}
    for row, k in enumerate(selected):
        refs = []
        for role in ROLES:
            with Image.open(SOURCES[k] / "references" / (role + ".png")) as im:
                refs.append(normalized(im.convert("RGBA"), framing(im)))
        levels = report[k] = []
        for level in range(3):
            charts = []
            measurements = []
            for t, board in enumerate(frames):
                pictures = [refs]
                for idx, method in enumerate(["before", "fit"]):
                    path = OUT / "renders" / f"{k}-{level}-{method}-{t:02d}.png"
                    if not level and not idx:
                        path = TREAD / k / "renders" / f"after-{t:02d}.png"
                    with Image.open(path) as im:
                        tiles = [
                            im.crop(
                                (
                                    j % 4 * 384,
                                    j // 4 * 384,
                                    j % 4 * 384 + 384,
                                    j // 4 * 384 + 384,
                                )
                            )
                            for j in range(8)
                        ]
                        if not t:
                            charts.append([framing(tile) for tile in tiles])
                        pictures.append(
                            [
                                normalized(tile, frame)
                                for tile, frame in zip(tiles, charts[idx], strict=True)
                            ]
                        )
                measurements.append(
                    [compare(*group) for group in zip(*pictures, strict=True)]
                )
                if level:
                    continue
                draw = ImageDraw.Draw(board)
                top = 48 + row * 412
                draw.rectangle((0, 0, 750, 48), fill="#15304a")
                draw.text(
                    (375, top + 15),
                    {"taxi": "Táxi", "car": "Viatura"}.get(k, k),
                    anchor="mm",
                    fill="#15304a",
                    font=ImageFont.truetype("arial.ttf", 21),
                )
                for col, views in enumerate(pictures):
                    draw.text(
                        (125 + 250 * col, 24),
                        ["Referência", "Anterior", "Ajustado"][col],
                        anchor="mm",
                        fill="white",
                        font=ImageFont.truetype("arial.ttf", 20),
                    )
                    for view, cy in [(0, 145), (1, 335)]:
                        tile = Image.fromarray(views[view])
                        tile = tile.crop(tile.getchannel("A").getbbox())
                        tile.thumbnail(
                            (236, 212 if view == 0 else 142), Image.Resampling.LANCZOS
                        )
                        board.paste(
                            tile,
                            (
                                125 + 250 * col - tile.width // 2,
                                top + cy - tile.height // 2,
                            ),
                            tile,
                        )
            values = np.asarray(measurements)
            delta = values[:, :, 1] - values[:, :, 0]
            ok = (delta[:, :, 0] >= 0) & (delta[:, :, 1] <= 0) & (delta[:, :, 2] <= 0)
            levels.append(
                dict(
                    means=values.mean((0, 1)).tolist(),
                    per_view=values.mean(0).tolist(),
                    passed=int(ok.sum()),
                    worst=[
                        float(delta[:, :, 0].min()),
                        *delta[:, :, 1:].max((0, 1)).tolist(),
                    ],
                )
            )
            print(k, level, ok.sum(), np.round(levels[-1]["worst"], 4), flush=True)
    frames[0].save(OUT / "phone.png")
    pal = Image.fromarray(np.vstack([np.asarray(f) for f in frames[::6]])).quantize(256)
    seq = [f.quantize(palette=pal, dither=Image.Dither.NONE) for f in frames]
    seq[0].save(
        OUT / "phone.gif", save_all=True, append_images=seq[1:], duration=100, loop=0
    )
    (ROOT / "docs/experimentos/chassis-motion.json").write_text(
        json.dumps(report, indent=2) + "\n"
    )


if __name__ == "__main__":
    choices = json.loads((ROOT / "docs/experimentos/chassis-search.json").read_text())
    stage(choices)
    audit(choices)
