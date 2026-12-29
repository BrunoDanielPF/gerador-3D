"""Compare identical animations with and without fixed tire remnants."""

import json
import sys
from types import SimpleNamespace
import zipfile
from PIL import Image, ImageDraw, ImageFont
import numpy as np
from beta_tread import SOURCES, OUT as TREAD, ROOT
from scripts.beta_wheel_review import godot
from private_studio.clearance import trim
from app.rigid_parts import cap_uv


PAINT = "--paint" in sys.argv
OUT = TREAD.parent / ("clearance-paint" if PAINT else "clearance")


def run():
    report = {}
    (OUT / "source").mkdir(parents=True, exist_ok=True)
    items = []
    for key, folder in SOURCES.items():
        rig = key if key in ("capy", "cat") else "car"
        pack = OUT / key / rig
        pack.mkdir(parents=True, exist_ok=True)
        levels = json.loads((folder / "metadata.json").read_text())["motion"]["levels"]
        src = TREAD / key / "pack"
        for fraction in [0.48, 0.44, 0.4, 0.36, 0.32, 0.28, 0.24]:
            results = []
            try:
                for i, row in enumerate(levels):
                    name = f"motion-{i}.glb"
                    with Image.open(
                        folder / ("model" + (f"-lod{i}" if i else "") + "-texture.png")
                    ) as im:
                        uv = cap_uv(SimpleNamespace(baseColorTexture=im), "wheels")
                    params = row["proposal"]["fit"]["parameters"]
                    results.append(
                        trim(
                            src / name,
                            pack / name,
                            folder,
                            params,
                            [uv[0], 1 - uv[1]],
                            params[4] * fraction,
                            paint_only=PAINT,
                        )
                    )
            except ValueError as exc:
                print(key, fraction, exc, flush=True)
                if str(exc) not in (
                    "Floor too high",
                    "Unrelated underbody geometry",
                    "Unsafe cut",
                ):
                    raise
                continue
            break
        else:
            raise ValueError(key)
        print(key, fraction, flush=True)
        with zipfile.ZipFile(pack / "godot-asset.zip", "w") as z:
            for i in range(3):
                z.write(pack / f"motion-{i}.glb", f"motion-{i}.glb")
        godot(pack.parent, "check_package_motion.gd", [rig])
        for i in range(3):
            poses = [
                json.loads((base / f"poses-{i}.json").read_text())
                for base in [pack, TREAD / key / "after" / rig]
            ]
            if poses[0] != poses[1] or len(poses[0]) != 33:
                raise ValueError("Pose drift")
        report[key] = dict(fraction=fraction, levels=results)
        (OUT / "source" / (key + ".glb")).write_bytes(
            (pack / "motion-0.glb").read_bytes()
        )
        items.append(dict(id=key, unlit=True, motion=True))
    (OUT / "plan.json").write_text(json.dumps(report))
    (OUT / "sources.json").write_text(json.dumps(items))
    godot(OUT, "render_beta.gd", [], False)


def audit():
    report = json.loads((OUT / "plan.json").read_text())
    boards = [Image.new("RGB", (640, 824), "#edf2f6") for _ in range(24)]
    roles = [
        "front",
        "front_left",
        "left",
        "back_left",
        "back",
        "back_right",
        "right",
        "front_right",
    ]
    for i, (key, folder) in enumerate(SOURCES.items()):
        x, y = [(170, 238), (193, 294), (181, 294), (174, 242)][i]
        references = []
        scores = []
        changed = 0
        for t, board in enumerate(boards):
            d = ImageDraw.Draw(board)
            d.rectangle((0, 0, 640, 48), fill="#15304a")
            d.text(
                (320, 63 + i * 194),
                ["Táxi", "Gato", "Capivara", "Viatura"][i],
                anchor="mm",
                fill="#15304a",
                font=ImageFont.truetype("arial.ttf", 19),
            )
            paths = [
                TREAD / key / "renders" / f"after-{t:02d}.png",
                OUT / "renders" / f"{key}-{t:02d}.png",
            ]
            masks = []
            for col, path in enumerate(paths):
                d.text(
                    (160 + 320 * col, 24),
                    ["Antes", "Pintura da base" if PAINT else "Recorte da base"][col],
                    anchor="mm",
                    fill="white",
                    font=ImageFont.truetype("arial.ttf", 21),
                )
                with Image.open(path) as im:
                    pic = im.crop((384 + x - 72, y - 39, 384 + x + 72, y + 39)).resize(
                        (310, 168), Image.Resampling.LANCZOS
                    )
                    board.paste(pic, (5 + 320 * col, 77 + i * 194), pic)
                    masks.append(np.asarray(im)[:, :, 3] > 127)
            row = []
            for idx, role in enumerate(roles):
                left = idx % 4 * 384
                top = idx // 4 * 384
                a, b = [m[top : top + 384, left : left + 384] for m in masks]
                if not t:
                    with Image.open(folder / "references" / (role + ".png")) as raw:
                        ref = raw.getchannel("A")
                        ref = ref.crop(ref.getbbox())
                        xx, yy = np.where(a)[1], np.where(a)[0]
                        size = (int(np.ptp(xx)) + 1, int(np.ptp(yy)) + 1)
                        scale = max(size) / max(ref.size)
                        ref = ref.resize(
                            tuple(round(n * scale) for n in ref.size),
                            Image.Resampling.LANCZOS,
                        )
                        canvas = Image.new("L", (384, 384))
                        canvas.paste(
                            ref,
                            (
                                int(xx.min() + (size[0] - ref.width) / 2),
                                int(yy.min() + (size[1] - ref.height) / 2),
                            ),
                        )
                        references.append(np.asarray(canvas) > 127)
                ref = references[idx]
                row.append([float((ref & m).sum() / (ref | m).sum()) for m in (a, b)])
                changed += int((a != b).sum())
            scores.append(row)
        values = np.asarray(scores)
        delta = values[:, :, 1] - values[:, :, 0]
        report[key].update(
            means=values.mean((0, 1)).tolist(),
            by_view=values.mean(0).tolist(),
            worst=float(delta.min()),
            better=int((delta > 0).sum()),
            worse=int((delta < 0).sum()),
            alpha_changes=changed,
        )
        print(
            key,
            values.mean((0, 1)),
            delta.min(),
            (delta > 0).sum(),
            (delta < 0).sum(),
            changed,
        )
    boards[9].save(OUT / "phone.png")
    pal = Image.fromarray(np.vstack([np.asarray(f) for f in boards[::6]])).quantize(256)
    seq = [f.quantize(palette=pal, dither=Image.Dither.NONE) for f in boards]
    seq[0].save(
        OUT / "phone.gif", save_all=True, append_images=seq[1:], duration=100, loop=0
    )
    (ROOT / "docs/experimentos" / (OUT.name + ".json")).write_text(
        json.dumps(report, indent=2) + "\n"
    )


if __name__ == "__main__":
    run()
    audit()
