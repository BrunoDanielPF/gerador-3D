"""Control muzzle displacement, cheek sag and all eight contours at three LODs."""

import json
from pathlib import Path
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_eye_rays import (
    ROOT,
    CASES,
    metrics,
    detect,
    references,
    tracks,
    align,
    load_paint_mesh,
    depths_for,
    proposed,
    export,
)
from private_studio.cheek import compare, check
from app.texturing import SurfaceRenderer

OUT = ROOT / "data/experiments/cheek"
MODES = ["original", "joined", "bridge", "taper", "rim"]


def summary(depths, cams, targets):
    data = metrics(depths, cams, targets)
    return dict(
        iou=data["iou"],
        errors=[a["surface"]["error"] if a["surface"] else None for a in data["eyes"]],
    )


def run():
    OUT.mkdir(exist_ok=True, parents=True)
    report = {}
    sheet = Image.new("RGB", (1400, 1180), "#1b2839")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.truetype("arial.ttf", 21)
    for i, label in enumerate(
        [
            "Original",
            "Faixa contínua",
            "Limite inferior",
            "Centro protegido",
            "Faixa limitada",
        ]
    ):
        draw.text((140 + 280 * i, 28), label, font=font, fill="white", anchor="mm")
    for k, ident in CASES.items():
        entry = report[k] = {}
        folder = ROOT / "data/models" / ident
        group = detect(references(folder))
        if not group:
            entry["skip"] = "unrecognized"
            continue
        transforms = {}
        cams = align(
            load_paint_mesh(folder / "model.glb"), folder, 512, transforms=transforms
        )
        matrices = {r: c[0] for r, c in cams.items()}
        targets = tracks(group, transforms)
        centers = [t["front"][0] for t in targets]
        for i, filename in enumerate(["model.glb", "model-lod1.glb", "model-lod2.glb"]):
            src = folder / filename
            original = load_paint_mesh(src)
            before = depths_for(original, matrices)
            if i == 0:
                plan = proposed(
                    metrics(before, cams, targets)["eyes"],
                    before,
                    targets,
                    matrices["front"],
                )
                if not plan:
                    entry["skip"] = "unconfirmed"
                    break
            row = entry[filename] = {"original": summary(before, cams, targets)}
            for j, mode in enumerate(MODES):
                mesh = original
                if j:
                    dst = OUT / (k + "-" + mode + "-" + filename)
                    try:
                        export(src, dst, plan, mode, transport_tangents=True)
                    except ValueError as exc:
                        row[mode] = dict(rejected=[str(exc)])
                        continue
                    mesh = load_paint_mesh(dst)
                    after = depths_for(mesh, matrices)
                    item = row[mode] = summary(after, cams, targets)
                    item.update(
                        compare(
                            before["front"], after["front"], matrices["front"], centers
                        )
                    )
                    item["rejected"] = check(row["original"], item)
                if not i:
                    renderer = SurfaceRenderer(mesh, clay=True)
                    try:
                        for h, role in enumerate(["front", "front_left", "left"]):
                            frame = renderer.render(matrices[role], 512)
                            im = Image.fromarray(
                                (np.clip(frame, 0, 1) * 255).astype("uint8")
                            )
                            x, y = (
                                np.mean([t[role][0] for t in targets if role in t], 0)
                                .round()
                                .astype(int)
                            )
                            im = im.crop((x - 93, y - 62, x + 93, y + 62)).resize(
                                (276, 184)
                            )
                            sheet.paste(
                                im,
                                (
                                    2 + j * 280,
                                    54 + list(CASES).index(k) * 562 + h * 186,
                                ),
                                im,
                            )
                    finally:
                        renderer.close()
            print(
                k,
                i,
                [
                    (
                        mode,
                        item.get("rejected"),
                        round(item.get("muzzle_max", -1), 2),
                        round(item.get("inward_p95", -1), 2),
                    )
                    for mode, item in row.items()
                ],
                flush=True,
            )
    sheet.save(OUT / "comparison.png")
    (ROOT / "docs/experimentos/cheek.json").write_text(
        json.dumps(report, indent=2) + "\n"
    )


if __name__ == "__main__":
    run()
