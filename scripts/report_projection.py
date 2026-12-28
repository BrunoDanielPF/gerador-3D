"""Independent re-render of serialized GLBs, with the previous camera orbit and crop."""

from audit_paint import (
    ROOT,
    models,
    CASES,
    audit,
    meta,
    mesh,
    frame,
    metrics,
    demo,
    known_cameras,
    SurfaceRenderer,
    rgba_image,
    np,
    Image,
    ImageDraw,
    ImageFont,
    json,
)
from app.surface_materials import protect_edges
import sys

adaptive = "--adaptive" in sys.argv
prior = audit.parent / "projection-v1" if adaptive else audit
run = audit.parent / ("projection-v2" if adaptive else "projection-v1")
out = ROOT / ("docs/images/adaptive" if adaptive else "docs/images/projection")
out.mkdir(exist_ok=True, parents=True)


def verify_border(mesh, change, seams):
    # Serialized UVs can round a sample into the outer ring of the raster mask.
    # Any difference there must be outside every bilinear sampling footprint.
    y, x = np.where(seams & (change.max(2) > 1))
    if not len(x):
        return
    pairs, count = np.unique(mesh.edges_sorted, axis=0, return_counts=True)
    a, b = (mesh.visual.uv[pairs[count == 1]] * len(change)).transpose(1, 0, 2)
    d = b - a
    length2 = np.maximum((d * d).sum(1), 1e-12)
    for center in np.column_stack((x, len(change) - 1 - y)) + 0.5:
        t = np.clip(((center - a) * d).sum(1) / length2, 0, 1)
        distance = np.linalg.norm(a + t[:, None] * d - center, axis=1).min()
        assert distance > np.sqrt(2), (center, distance)
        print("outer margin", center, distance, flush=True)


def frontal_head(current):
    """Use the highest confidence frontal head box, mapped like audit_paint.frame."""
    obs = json.loads((current / "observations.json").read_text(encoding="utf8"))
    heads = [
        item
        for item in obs["views"]["front"]
        if item["label"] == "a head" and item["score"] >= 0.26
    ]
    if not heads:
        return None
    with Image.open(current / "references/front.png") as im:
        x, y, u, v = im.getchannel("A").point(lambda a: 255 if a > 127 else 0).getbbox()
        mid = np.array([(x + u) // 2, (y + v) // 2])
        rad = int(max(u - x, v - y) * 0.55)
        bounds = np.array(max(heads, key=lambda item: item["score"])["box"]).reshape(
            2, 2
        )
        return (
            np.clip(
                np.rint((bounds * np.array(im.size) / 512 - mid) * 224 / rad + 224),
                0,
                448,
            )
            .astype(int)
            .ravel()
            .tolist()
        )


def compare(key):
    src = models / CASES[key]
    old = demo if key == "capy" else src
    previous = models / (prior / (key + ".txt")).read_text()
    current = models / (run / (key + ".txt")).read_text()
    camera = known_cameras(mesh(src, "model-high.glb"))
    data = meta(current)
    head = frontal_head(current)
    assert data["motion"]["accepted"]
    rows = []

    def render(obj):
        rr = SurfaceRenderer(obj)
        try:
            return {
                r: rgba_image(rr.render(matrix, 640))
                for r, (_, matrix) in camera.items()
            }
        finally:
            rr.close()

    saved = render(mesh(old))
    for i, lod in enumerate(data["lods"]):
        file = lod["file"]
        before, after = mesh(previous, file), mesh(current, file)
        np.testing.assert_array_equal(before.faces, after.faces)
        np.testing.assert_allclose(before.vertices, after.vertices, atol=1e-6, rtol=0)
        np.testing.assert_allclose(before.visual.uv, after.visual.uv, atol=1e-6, rtol=0)
        a, b = [
            np.asarray(m.visual.material.baseColorTexture, dtype=int)
            for m in [before, after]
        ]
        np.testing.assert_array_equal(b, np.array(Image.open(current / lod["texture"])))
        change = abs(a - b)
        baseline = mesh(models / (audit / (key + ".txt")).read_text(), file)
        initial = np.asarray(baseline.visual.material.baseColorTexture, dtype=int)
        # Both variants start at this atlas and can independently move by 18.
        for texture in (a, b):
            assert abs(texture - initial).max() <= 19
        seams = protect_edges(before, len(a))[::-1]
        verify_border(before, change, seams)
        verify_border(after, change, protect_edges(after, len(b))[::-1])
        rendered = [saved, render(before), render(after)]
        images = {}
        for role in camera:
            box = saved[role].getchannel("A").getbbox()
            ref = Image.open(src / "references" / (role + ".png")).convert("RGBA")
            images[role] = [frame(ref)] + [frame(d[role], box) for d in rendered]
        if i == 0:
            main = images
        report = lod["regional_projection"]
        scores = {r: metrics(row) for r, row in images.items()}
        print(key, i, report["selected"], flush=True)
        for metric in ["rgb", "edge", "sharpness"]:
            v = np.array([[c[metric] for c in line] for line in scores.values()])
            print(
                metric,
                v.mean(0).round(4),
                round((v[:, 2] - v[:, 1]).max(), 4),
                flush=True,
            )
        rows.append(
            dict(
                method=report["selected"],
                wheel_support=report.get("wheel_support"),
                head=(
                    metrics([im.crop(head) for im in images["front"]]) if head else None
                ),
                scores=scores,
                changed=int((change > 0).any(2).sum()),
                max_boundary=int(change[seams].max()),
            )
        )
    (run / (key + ".json")).write_text(json.dumps(rows, indent=2))
    return main


def board(rows, path):
    w = 314
    h = 314 if path.endswith(".jpg") else 273
    canvas = Image.new("RGB", (3 * w, len(rows) * h + 54), "#162636")
    draw = ImageDraw.Draw(canvas)
    label = "Projeção v1" if adaptive else "Auditoria anterior"
    for i, title in enumerate(
        ["Referência", label, "Adaptativa" if adaptive else "Atual"]
    ):
        draw.text(
            (w * (i + 0.5), 26),
            title,
            fill="white",
            anchor="mm",
            font=ImageFont.truetype("arialbd.ttf", 23),
        )
    for j, (images, box) in enumerate(rows):
        for i, index in enumerate([0, 2, 3]):
            tile = (
                images[index].crop(box).resize((w - 4, h - 4), Image.Resampling.LANCZOS)
            )
            canvas.paste(tile, (i * w + 2, j * h + 54), tile)
    canvas.save(out / path, quality=96)


if __name__ == "__main__":
    panels = []
    for k in [k for k in sys.argv[1:] if k != "--adaptive"] or [
        "fisher",
        "cat",
        "capy",
        "chest",
    ]:
        images = compare(k)
        box = (120, 10, 328, 191) if k != "chest" else (0, 30, 448, 418)
        board([(v, (0, 0, 448, 448)) for v in images.values()], k + ".jpg")
        panels.append((images["front"], box))
    if len(panels) == 4:
        board(panels, "compare.png")
