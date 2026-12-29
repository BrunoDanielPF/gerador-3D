"""Compare both paint variants in the same original and calibrated cameras."""

import sys
from pathlib import Path
import json
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_alpha_pose import (
    CASES,
    ROOT,
    REPORT,
    OUT,
    load_paint_mesh,
    align,
    calibrate,
    detect,
    references,
)
from app.texturing import SurfaceRenderer
from app.regional_projection import strength
from private_studio.drawn_eyes import score
from private_studio.alpha_pose import adjust


def run():
    result = {}
    sheet = Image.new("RGB", (930, 1310), "#e8eef4")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.truetype("arial.ttf", 24)
    for col, title in enumerate(["Referência", "Oito vistas", "Recalibrada"]):
        draw.text((155 + 310 * col, 30), title, font=font, anchor="mm", fill="#17344a")
    for idx, (k, name) in enumerate(CASES.items()):
        folder = ROOT / "data/models" / name
        group = detect(references(folder))
        mesh = load_paint_mesh(folder / "model.glb")
        t = {}
        base = align(mesh, folder, 512, transforms=t)
        fit, stats = calibrate(mesh, base)
        middle = {}
        for role, (matrix, ref) in base.items():
            angle, dx, dy = stats[role]["pose"]
            mid = adjust(matrix, mesh.bounds.mean(0), angle / 2)
            mid[:2, 3] += np.array([dx, -dy]) / 512
            middle[role] = (mid, ref)
        assert (
            stats
            == json.loads((REPORT / "alpha-pose.json").read_text())["illustrations"][k][
                "views"
            ]
        )
        origin = (
            OUT / k / "base"
            if k == "chest"
            else OUT.parent / "drawn-eyes" / k / "parallel"
        )
        textures = []
        for stage in [origin, OUT / k / "fit"]:
            test = load_paint_mesh(stage / "model.glb")
            assert (
                np.array_equal(test.vertices, mesh.vertices)
                and np.array_equal(test.visual.uv, mesh.visual.uv)
                and np.array_equal(mesh.faces, test.faces)
            )
            textures.append(
                np.array(test.visual.material.baseColorTexture.convert("RGB"))[::-1]
            )
        renderer = SurfaceRenderer(mesh, uv_pass=True)
        result[k] = {}
        try:
            for mode, cams in [("base", base), ("middle", middle), ("fit", fit)]:
                views = result[k][mode] = {}
                for role, (matrix, ref) in cams.items():
                    coords = renderer.render(matrix, 512, positions=True)
                    valid = (coords[:, :, 3] > 0.5) & (ref[:, :, 3] > 200)
                    valid = cv2.erode(
                        valid.astype("uint8"), np.ones((7, 7), "uint8")
                    ).astype(bool)
                    frames = [ref]
                    views[role] = {}
                    for tex, key in zip(textures, ["before", "after"]):
                        uv = coords[:, :, :2] * np.array(tex.shape[1::-1]) - 0.5
                        rgb = cv2.remap(tex, uv.astype("f"), None, cv2.INTER_LINEAR)
                        img = np.dstack(
                            [rgb, ((coords[:, :, 3] > 0.5) * 255).astype("uint8")]
                        )
                        frames.append(img)
                        a, b = ref[:, :, :3].astype("f"), rgb.astype("f")
                        metrics = views[role][key] = dict(
                            color=float(abs(a - b)[valid].mean()),
                            edge=float(abs(strength(a) - strength(b))[valid].mean()),
                        )
                        if group and role in group:
                            scale, offset = t[role]
                            boxes = np.array([m["box"] for m in group[role]]) * scale
                            boxes[:, :2] += offset
                            metrics["eye"] = score(ref, img, boxes)["overlap"]
                    if mode == "middle" and role in ["front", "front_left"]:
                        if group:
                            x, y = (
                                np.mean(boxes[:, :2] + boxes[:, 2:] / 2, 0)
                                .round()
                                .astype(int)
                            )
                            w = 82 if np.ptp(boxes[:, 0]) > 45 else 58
                        else:
                            x, y, w = 256, 256, 240
                        for i, pic in enumerate(frames):
                            crop = (
                                Image.fromarray(pic)
                                .crop((x - w, y - w // 2, x + w, y + w // 2))
                                .resize((304, 152))
                            )
                            sheet.paste(
                                crop,
                                (4 + 310 * i, 60 + 312 * idx + 156 * (role != "front")),
                                crop,
                            )
                print(
                    k,
                    mode,
                    [
                        (
                            key,
                            round(
                                float(
                                    np.mean(
                                        [
                                            v["after"][key] - v["before"][key]
                                            for v in views.values()
                                            if key in v["after"]
                                        ]
                                    )
                                ),
                                3,
                            ),
                        )
                        for key in (
                            ["color", "edge", "eye"] if group else ["color", "edge"]
                        )
                    ],
                )
        finally:
            renderer.close()
    sheet.save(OUT / "comparison.png")
    (REPORT / "pose-paint.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    run()
