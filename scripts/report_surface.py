from study_surface import sample, run, mesh, json, np
from app.surface_materials import classify, features, loss
from app.face_regions import detect_regions
from PIL import Image
from app.surface_materials import box
from app.surface_materials import COLORS, paint
from compare_painted_levels import known_cameras, SurfaceRenderer, rgba_image
from PIL import ImageDraw, ImageFont
from study_surface import ROOT

scores = []
for k in ["cat", "capy"]:
    d, obs, p = sample(k)
    marks = features(p, obs)
    eyes = detect_regions(
        {r: Image.fromarray(z[0]) for r, z in p["refs"].items()},
        {r: box(obs["views"][r], "a head") for r in ("front", "left", "right")},
    )["profiles"]
    for file in ["model.glb", "model-lod1.glb", "model-lod2.glb"]:
        old = mesh(d, file)
        _, keep, xyz, rgb, samples = classify(old, p, marks)
        after = np.array(
            mesh(run / k / "product", file).visual.material.baseColorTexture
        )[::-1][keep]
        mask = samples["eyes"][0]
        for role, (x, y, u, v) in eyes.items():
            ref = p["refs"][role][0][y:v, x:u, :3]
            ref = ref[ref[:, :, 0] < 105]
            use = mask & ((xyz[:, 0] > np.mean(xyz[mask, 0])) == (role == "left"))
            scores.append([k, file, role, loss(rgb[use], ref), loss(after[use], ref)])
print(len(scores), np.mean([s[3:] for s in scores], axis=0))
assert all(a > b for *_, a, b in scores)
(run / "profiles.json").write_text(json.dumps(scores))
out = ROOT / "docs/images/surface"
out.mkdir(exist_ok=True, parents=True)
canvas = Image.new("RGB", (900, 1048), "#162438")
draw = ImageDraw.Draw(canvas)
font = ImageFont.truetype("arialbd.ttf", 23)
for i, title in enumerate(["Antes", "Segmentação", "Atual"]):
    draw.text((150 + 300 * i, 25), title, font=font, fill="white", anchor="mm")
for j, (k, role) in enumerate(
    [("fisher", "front"), ("fisher", "back"), ("cat", "front"), ("capy", "front")]
):
    d, o, p = sample(k)
    mask = mesh(d)
    paint(mask, p, features(p, o), preview=True)
    camera = known_cameras(mesh(d))[role][1]
    for i, obj in enumerate([mesh(d), mask, mesh(run / k / "product")]):
        rr = SurfaceRenderer(obj)
        try:
            im = rgba_image(rr.render(camera, 930))
        finally:
            rr.close()
        top = im.getchannel("A").getbbox()[1] + (55 if k == "fisher" else 43)
        tile = im.crop((317, top, 613, top + 230))
        x, y = i * 300 + 2, j * 234 + 50
        draw.rectangle((x, y, x + 295, y + 229), fill="#354961")
        canvas.paste(tile, (x, y), tile)
for i, (color, title) in enumerate(
    zip(COLORS.values(), ["Olhos", "Pele / pelo", "Focinho", "Cabelo", "Roupa"])
):
    x = i * 176 + 26
    draw.ellipse((x, 1004, x + 20, 1024), fill=color)
    draw.text((x + 30, 1015), title, font=font, anchor="lm", fill="white")
canvas.save(out / "compare.png")
