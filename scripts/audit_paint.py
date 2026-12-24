"""Compare serialized assets under one camera orbit without studio lighting."""

from replay_paint import (
    models,
    CASES,
    ROOT,
    run,
    meta,
    demo,
    audit,
    best,
    mesh,
    json,
    np,
    digest,
)
from compare_painted_levels import known_cameras, SurfaceRenderer, rgba_image
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import binary_erosion, sobel, distance_transform_edt
import sys

out = ROOT / "docs/images/audit"
out.mkdir(exist_ok=True, parents=True)


def frame(im, box=None):
    if box is None:
        box = im.getchannel("A").point(lambda x: 255 if x > 127 else 0).getbbox()
    x, y, u, v = box
    mid = (x + u) // 2, (y + v) // 2
    rad = int(max(u - x, v - y) * 0.55)
    return im.crop((mid[0] - rad, mid[1] - rad, mid[0] + rad, mid[1] + rad)).resize(
        (448, 448), Image.Resampling.LANCZOS
    )


def metrics(images):
    arr = np.array([np.asarray(im, dtype=float) for im in images])
    masks = arr[:, :, :, 3] > 127
    inside = binary_erosion(masks.all(0), iterations=3)
    assert inside.sum() > 1000
    colors = arr[:, :, :, :3]

    def edges(rgb):
        gray = rgb.mean(2)
        return np.hypot(sobel(gray, 0), sobel(gray, 1)) / 8

    detail = np.array([edges(rgb) for rgb in colors])
    result = []
    for i in range(1, len(images)):
        overlap = (masks[i] & masks[0]).sum() / (masks[i] | masks[0]).sum()
        diff = abs(colors[i] - colors[0]).mean(2)
        edge = detail[i] > 18
        ref = detail[0] > 18

        def miss(a, b):
            return (
                (distance_transform_edt(~(b & inside))[a & inside] > 3).mean()
                if (a & inside).any()
                else 1.0
            )

        result.append(
            dict(
                rgb=float(diff[inside].mean()),
                iou=float(overlap),
                sharpness=float(
                    detail[i][inside].mean() / max(detail[0][inside].mean(), 0.001)
                ),
                edge=float((miss(edge, ref) + miss(ref, edge)) / 2),
            )
        )
    return result


def evaluate(k):
    src = models / CASES[k]
    previous = demo if k == "capy" else src
    assert digest(src / "source.png") == digest(previous / "source.png")
    assert digest(src / "model-high.glb") == digest(previous / "model-high.glb")
    current = models / (audit / (k + ".txt")).read_text()
    baseline = run.parent / "materials-v1" / k / "product"
    report = {"id": current.name, "levels": []}
    for row in meta(current)["lods"]:
        file = row["file"]
        actual, study = mesh(current, file), mesh(best(k), file)
        same = actual.vertices.shape == study.vertices.shape and np.allclose(
            actual.vertices, study.vertices, atol=1e-6, rtol=0
        )
        tex = lambda m: np.array(m.visual.material.baseColorTexture, dtype=int)
        report["levels"].append(
            dict(
                vertices=bool(same),
                faces=np.array_equal(actual.faces, study.faces),
                uv=bool(
                    same
                    and np.allclose(
                        actual.visual.uv, study.visual.uv, atol=1e-6, rtol=0
                    )
                ),
                texture=float(abs(tex(actual) - tex(study)).mean()),
            )
        )
    cameras = known_cameras(mesh(src, "model-high.glb"))
    views = {
        role: [frame(Image.open(src / "references" / (role + ".png")).convert("RGBA"))]
        for role in cameras
    }
    boxes = {}
    for folder in [previous, baseline, best(k), current]:
        renderer = SurfaceRenderer(mesh(folder))
        try:
            for role, (_, matrix) in cameras.items():
                img = rgba_image(renderer.render(matrix, 640))
                boxes.setdefault(role, img.getchannel("A").getbbox())
                views[role].append(frame(img, boxes[role]))
        finally:
            renderer.close()
    report["views"] = {role: metrics(images) for role, images in views.items()}
    levels = {r: [v[0], v[4]] for r, v in views.items()}
    for file in ["model-lod1.glb", "model-lod2.glb"]:
        renderer = SurfaceRenderer(mesh(current, file))
        try:
            for role, (_, matrix) in cameras.items():
                levels[role].append(
                    frame(rgba_image(renderer.render(matrix, 640)), boxes[role])
                )
        finally:
            renderer.close()
    report["reduction"] = {role: metrics(images) for role, images in levels.items()}
    report["review"] = [
        r
        for r, (old, _, _, new) in report["views"].items()
        if new["rgb"] > old["rgb"] or new["edge"] > old["edge"]
    ]
    report["equivalent"] = all(
        v["vertices"] and v["faces"] and v["uv"] and v["texture"] == 0
        for v in report["levels"]
    )
    print("Review", report["review"], "Equivalent", report["equivalent"], flush=True)
    (audit / (k + ".json")).write_text(json.dumps(report, indent=2))
    print(k, report["levels"], flush=True)
    for metric in ["rgb", "edge", "sharpness", "iou"]:
        vals = np.array([[m[metric] for m in row] for row in report["views"].values()])
        print(
            metric,
            vals.mean(0).round(4),
            int((vals[:, 3] < vals[:, 0]).sum()),
            flush=True,
        )
    return views


def board(rows, path, size, study=False):
    w, h = size
    canvas = Image.new("RGB", (w * 3, h * len(rows) + 52), "#182737")
    draw = ImageDraw.Draw(canvas)
    for i, title in enumerate(
        ["Referência", "Estudo" if study else "Salvo anterior", "Reexportado"]
    ):
        draw.text(
            (w * (i + 0.5), 25),
            title,
            fill="white",
            font=ImageFont.truetype("arialbd.ttf", 23),
            anchor="mm",
        )
    for j, (images, box) in enumerate(rows):
        for i, col in enumerate([0, 3 if study else 1, 4]):
            tile = (
                images[col].crop(box).resize((w - 4, h - 4), Image.Resampling.LANCZOS)
            )
            canvas.paste(tile, (i * w + 2, j * h + 54), tile)
    canvas.save(out / path, quality=96)


if __name__ == "__main__":
    panels = []
    for k in sys.argv[1:] or ["capy", "cat", "fisher", "chest"]:
        views = evaluate(k)
        board([(v, (0, 0, 448, 448)) for v in views.values()], k + ".jpg", (320, 320))
        if k == "cat":
            board(
                [
                    (views[r], (0, 0, 448, 448))
                    for r in ("front_left", "left", "back_left")
                ],
                "alignment.jpg",
                (320, 320),
                study=True,
            )
        panels.append(
            (views["front"], (115, 13, 333, 203) if k != "chest" else (0, 28, 448, 420))
        )
    board(panels, "compare.jpg", (308, 268))
