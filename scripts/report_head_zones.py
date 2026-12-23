"""Paired crops rendered from exported meshes with a shared camera."""

from study_head_zones import ROOT, dest, source, mesh, json
from compare_painted_levels import known_cameras, SurfaceRenderer, rgba_image
from PIL import Image, ImageDraw, ImageFont

out = ROOT / "docs/images/head-zones"
out.mkdir(exist_ok=True, parents=True)
scores = json.loads((dest / "report.json").read_text())
canvas = Image.new("RGB", (840, 1200), "#152233")
draw = ImageDraw.Draw(canvas)
title = ImageFont.truetype("arialbd.ttf", 27)
font = ImageFont.truetype("arial.ttf", 23)
for j, (k, name, role) in enumerate(
    [
        ("fisher", "Pescador", "back_left"),
        ("cat", "Gato", "front"),
        ("capy", "Capivara", "front"),
    ]
):
    y = j * 400
    old = mesh(source(k))
    matrix = known_cameras(old)[role][1]
    row = scores[k][0]
    change = 1 - row["after"]["mean"] / row["before"]["mean"]
    draw.text((24, y + 12), name, font=title, fill="white")
    draw.text(
        (812, y + 30),
        f"Erro nas emendas   -{change:.1%}".replace(".", ","),
        font=font,
        fill="#91f4dd",
        anchor="rm",
    )
    for i, m in enumerate([old, mesh(dest / k / "product")]):
        r = SurfaceRenderer(m)
        try:
            im = rgba_image(r.render(matrix, 1280))
        finally:
            r.close()
        if i == 0:
            top = im.getchannel("A").getbbox()[1]
            center = 640
            box = (center - 235, top - 7, center + 235, top + 337)
        tile = im.crop(box).resize((410, 300), Image.Resampling.LANCZOS)
        x = 7 + 420 * i
        draw.rectangle((x, y + 54, x + 409, y + 354), fill="#344659")
        canvas.paste(tile, (x, y + 54), tile)
        draw.text(
            (x + 205, y + 376),
            ["Antes", "Atual"][i],
            fill="white",
            anchor="mm",
            font=font,
        )
canvas.save(out / "compare.png")
