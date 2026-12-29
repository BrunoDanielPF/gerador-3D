"""Fixed camera eye triangulation and static depth trial."""

import hashlib
import json
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.experiment_facial_tracks import CASES, ROOT
from private_studio.drawn_eyes import detect, references
from private_studio.eye_rays import tracks, measure, depths_for, project
from private_studio.eye_depth import export
from private_studio.silhouette import align
from app.asset_attributes import load_paint_mesh

OUT = ROOT / "data/experiments/eye-rays"


def proposed(rows, depths, targets, matrix):
    if any(r["state"] != "surface_unconfirmed" or not r["surface"] for r in rows):
        return None
    points = []
    for track in targets:
        x, y = np.rint(track["front"][0]).astype(int)
        p = depths["front"][y, x]
        if p[3] < 0.5:
            return None
        points.append(p[:3])
    ray = -matrix[2, :3] / np.linalg.norm(matrix[2, :3])
    offsets = [float((r["free"]["xyz"] - p) @ ray) for r, p in zip(rows, points)]
    size = float(np.linalg.norm(points[0] - points[1]) * 0.62)
    if offsets[0] * offsets[1] <= 0 or max(map(abs, offsets)) > size:
        return None
    return dict(
        anchors=np.array(points).tolist(), offsets=offsets, size=size, ray=ray.tolist()
    )


def metrics(depths, cams, targets):
    matrices = {r: c[0] for r, c in cams.items()}
    iou = {}
    for role, (_, ref) in cams.items():
        a = ref[:, :, 3] > 127
        b = depths[role][:, :, 3] > 0.5
        iou[role] = round(float((a & b).sum() / (a | b).sum()), 6)
    return dict(eyes=[measure(t, matrices, depths) for t in targets], iou=iou)


def run():
    OUT.mkdir(exist_ok=True, parents=True)
    report = {}
    for k, ident in CASES.items():
        folder = ROOT / "data/models" / ident
        group = detect(references(folder))
        entry = report[k] = {}
        if not group:
            entry["skip"] = "unrecognized"
            continue
        trans = {}
        cams = align(
            load_paint_mesh(folder / "model.glb"), folder, 512, transforms=trans
        )
        targets = tracks(group, trans)
        matrices = {r: c[0] for r, c in cams.items()}
        for level, file in enumerate(["model.glb", "model-lod1.glb", "model-lod2.glb"]):
            src = folder / file
            base = hashlib.sha256(src.read_bytes()).hexdigest()
            orig = depths_for(load_paint_mesh(src), matrices)
            row = entry[file] = dict(sha256=base, original=metrics(orig, cams, targets))
            if level == 0:
                plan = entry["plan"] = proposed(
                    row["original"]["eyes"], orig, targets, matrices["front"]
                )
            for mode, curve in (
                [("trial", False), ("regional", "regional"), ("joined", "joined")]
                if plan
                else []
            ):
                dst = OUT / (k + "-" + mode + "-" + file)
                try:
                    export(src, dst, plan, curve, transport_tangents=True)
                except ValueError as e:
                    row[mode + "_rejected"] = str(e)
                else:
                    after = depths_for(load_paint_mesh(dst), matrices)
                    row[mode] = metrics(after, cams, targets)
            if not level:
                diagram(k, cams, targets, row)
            assert hashlib.sha256(src.read_bytes()).hexdigest() == base
            print(
                k,
                file,
                row.get("joined_rejected", ""),
                [
                    (
                        [
                            round(e["surface"]["error"], 2) if e["surface"] else None
                            for e in row[m]["eyes"]
                        ],
                        round(np.mean(list(row[m]["iou"].values())), 4),
                    )
                    for m in ("original", "trial", "regional", "joined")
                    if m in row
                ],
                flush=True,
            )
    (ROOT / "docs/experimentos/eye-rays.json").write_text(
        json.dumps(report, indent=2) + "\n"
    )


def diagram(k, cams, targets, row):
    sheet = Image.new("RGB", (930, 920), "#eef3f7")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.truetype("arial.ttf", 21)
    for i, label in enumerate(["Frente", "Diagonal esquerda", "Perfil esquerdo"]):
        role = ["front", "front_left", "left"][i]
        matrix, ref = cams[role]
        active = [n for n, t in enumerate(targets) if role in t]
        x, y = np.rint(np.mean([targets[n][role][0] for n in active], 0)).astype(int)
        draw.text((155 + i * 310, 23), label, anchor="mm", font=font, fill="#143452")
        for j, mode in enumerate(["original", "trial", "regional", "joined"]):
            if mode not in row:
                continue
            pic = (
                Image.fromarray(ref)
                .crop((x - 65, y - 42, x + 65, y + 42))
                .resize((300, 194))
            )
            ox, oy = 5 + i * 310, 55 + j * 216
            sheet.paste(pic, (ox, oy), pic)
            for n in active:
                eye = row[mode]["eyes"][n]
                for method, color in [("surface", "#004bff"), ("free", "#04f592")]:
                    if eye[method]:
                        a, b = (
                            project(np.array(eye[method]["xyz"]), matrix)
                            - [x - 65, y - 42]
                            + 0.5
                        ) * [300 / 130, 194 / 84] + [ox, oy]
                        draw.ellipse(
                            (a - 6, b - 6, a + 6, b + 6), outline=color, width=3
                        )
    sheet.save(OUT / (k + ".png"))


def clay_panel():
    from app.texturing import SurfaceRenderer

    sheet = Image.new("RGB", (1225, 900), "#1b2839")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.truetype("arial.ttf", 22)
    for i, k in enumerate(["capy", "cat"]):
        folder = ROOT / "data/models" / CASES[k]
        src = folder / "model.glb"
        transforms = {}
        cams = align(load_paint_mesh(src), folder, 512, transforms=transforms)
        eyes = tracks(detect(references(folder)), transforms)
        for j, mode in enumerate(["original", "trial", "regional", "joined"]):
            path = src if j == 0 else OUT / (k + "-" + mode + "-model.glb")
            renderer = SurfaceRenderer(load_paint_mesh(path), clay=True)
            try:
                if i == 0:
                    draw.text(
                        (152 + 305 * j, 29),
                        ["Original", "Ajuste amplo", "Ajuste local", "Faixa contínua"][
                            j
                        ],
                        font=font,
                        anchor="mm",
                        fill="white",
                    )
                for h, role in enumerate(["front", "front_left"]):
                    pixels = renderer.render(cams[role][0], 512)
                    img = Image.fromarray((pixels.clip(0, 1) * 255).astype("uint8"))
                    x, y = np.rint(
                        np.mean([e[role][0] for e in eyes if role in e], axis=0)
                    ).astype(int)
                    pic = img.crop((x - 96, y - 66, x + 96, y + 66)).resize((300, 206))
                    sheet.paste(pic, (5 + j * 305, 54 + i * 420 + h * 208), pic)
            finally:
                renderer.close()
    sheet.save(OUT / "clay.png")


if __name__ == "__main__":
    run()
    clay_panel()
