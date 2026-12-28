"""Compare the same frozen master with nominal and candidate cameras."""

from audit_package_quality import (
    models,
    run,
    load_mesh,
    ZipFile,
    Image,
    ImageDraw,
    ImageFont,
    np,
    json,
)
from app.diagonal_views import matrix, ANGLES, crop, known_cameras, SurfaceRenderer

directory = run.parent / "diagonal-views"


def compare(key, example):
    folder = models / (run / (key + ".txt")).read_text().strip()
    report = json.loads((directory / (key + "-0.json")).read_text())["diagnosis"]
    with ZipFile(folder / "godot-asset.zip") as archive:
        master = load_mesh(archive, "model-high.glb")
    orbit = known_cameras(master)["front"][0]
    renderer = SurfaceRenderer(master, clay=True)
    rows = {}
    try:
        for entry in report.values():
            for label, data in entry["views"].items():
                ref = crop(
                    np.array(
                        Image.open(folder / "references" / (label + ".png")).convert(
                            "RGBA"
                        )
                    ),
                    384,
                )
                target = ref[:, :, 3] > 127
                tiles = [ref]
                row = rows[label] = {}
                for name, v in data.items():
                    mat = matrix(
                        orbit,
                        ANGLES[v["role"]] + v["yaw"],
                        v["elevation"],
                        v["orthographic"],
                    )
                    img = crop(
                        np.uint8(renderer.render(mat, 576).clip(0, 1) * 255), 384
                    )
                    mask = img[:, :, 3] > 127
                    row[name] = float((target & mask).sum() / (target | mask).sum())
                    tiles.append(img)
                if label == example:
                    selected = tiles
    finally:
        renderer.close()
    (directory / (key + "-master.json")).write_text(json.dumps(rows, indent=2))
    print(
        key,
        [
            round(float(np.mean([r[name] for r in rows.values()])) * 100, 2)
            for name in ("base", "direct", "opposite")
        ],
    )
    return selected


if __name__ == "__main__":
    sheet = Image.new("RGB", (1280, 1344), "#142435")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.truetype("arialbd.ttf", 24)
    for i, label in enumerate(
        ["Referência", "Câmera padrão", "Ângulo estimado", "Lado oposto"]
    ):
        draw.text((160 + 320 * i, 32), label, anchor="mm", fill="white", font=font)
    for i, (key, role) in enumerate(
        [
            ("chest", "front_left"),
            ("fisher", "front_right"),
            ("cat", "back_left"),
            ("capy", "back_right"),
        ]
    ):
        for j, data in enumerate(compare(key, role)):
            tile = Image.fromarray(data).resize((306, 306), Image.Resampling.LANCZOS)
            sheet.paste(tile, (j * 320 + 7, 71 + 320 * i), tile)
    sheet.save(models.parents[1] / "docs/images/diagonais.png")
