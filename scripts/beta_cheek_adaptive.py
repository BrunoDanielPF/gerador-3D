"""Evaluate the same bounded eye correction across all resolutions."""

from pathlib import Path
import sys
import json
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_cheek import (
    OUT,
    ROOT,
    CASES,
    detect,
    references,
    tracks,
    align,
    load_paint_mesh,
    depths_for,
    proposed,
    export,
    metrics,
    summary,
    compare,
    check,
    SurfaceRenderer,
)
from private_studio.cheek import constrain
from private_studio.drawn_eyes import render, score


def paint(mesh, folder, group, cams, t):
    return {
        r: score(a, b, boxes)["overlap"]
        for r, a, b, boxes in render(mesh, folder, group, fixed=(cams, t))
    }


def run():
    report = {}
    sheet = Image.new("RGB", (912, 1180), "#1b2839")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.truetype("arial.ttf", 22)
    for i, label in enumerate(["Original", "Faixa contínua", "Limite adaptativo"]):
        draw.text((152 + 304 * i, 24), label, font=font, fill="white", anchor="mm")
    for k, ident in CASES.items():
        folder = ROOT / "data/models" / ident
        group = detect(references(folder))
        if not group:
            report[k] = dict(skip="unrecognized")
            continue
        t = {}
        files = ["model.glb", "model-lod1.glb", "model-lod2.glb"]
        models = [load_paint_mesh(folder / name) for name in files]
        cams = align(models[0], folder, 512, transforms=t)
        matrices = {r: c[0] for r, c in cams.items()}
        targets = tracks(group, t)
        centers = [x["front"][0] for x in targets]
        before = [depths_for(m, matrices) for m in models]
        plan = proposed(
            metrics(before[0], cams, targets)["eyes"],
            before[0],
            targets,
            matrices["front"],
        )
        if not plan:
            report[k] = dict(skip="unconfirmed")
            continue
        gains = [
            constrain(mesh, plan, orig["front"], matrices["front"], centers)
            for mesh, orig in zip(models, before)
        ]
        plan["rim_gain"] = min(gains)
        info = report[k] = dict(gains=gains, levels={})
        print(k, gains, flush=True)
        for i, name in enumerate(files):
            dst = OUT / (k + "-adaptive-" + name)
            export(folder / name, dst, plan, "rim", transport_tangents=True)
            revised = load_paint_mesh(dst)
            orig = before[i]
            after = depths_for(revised, matrices)
            a = summary(orig, cams, targets)
            b = summary(after, cams, targets)
            b.update(compare(orig["front"], after["front"], matrices["front"], centers))
            rejection = check(a, b)
            a["marks"] = paint(models[i], folder, group, cams, t)
            b["marks"] = paint(revised, folder, group, cams, t)
            if any(b["marks"][r] < s for r, s in a["marks"].items()):
                rejection.append("paint")
            info["levels"][name] = dict(original=a, adjusted=b, rejected=rejection)
            print(
                name,
                b["errors"],
                b["muzzle_max"],
                b["inward_p95"],
                rejection,
                flush=True,
            )
            if not i:
                for j, m in enumerate(
                    [models[0], load_paint_mesh(OUT / (k + "-joined-" + name)), revised]
                ):
                    renderer = SurfaceRenderer(m, clay=True)
                    try:
                        for h, role in enumerate(["front", "front_left", "left"]):
                            frame = renderer.render(matrices[role], 512)
                            im = Image.fromarray(
                                (np.clip(frame, 0, 1) * 255).astype("uint8")
                            )
                            x, y = (
                                np.mean(
                                    [
                                        track[role][0]
                                        for track in targets
                                        if role in track
                                    ],
                                    0,
                                )
                                .round()
                                .astype(int)
                            )
                            im = im.crop((x - 93, y - 57, x + 93, y + 57)).resize(
                                (300, 184)
                            )
                            sheet.paste(
                                im,
                                (
                                    2 + j * 304,
                                    54 + list(CASES).index(k) * 562 + h * 186,
                                ),
                                im,
                            )
                    finally:
                        renderer.close()
    sheet.save(OUT / "adaptive.png")
    (ROOT / "docs/experimentos/cheek-adaptive.json").write_text(
        json.dumps(report, indent=2) + "\n"
    )


if __name__ == "__main__":
    run()
