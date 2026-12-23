"""Paired material audit on exported game models, preserving the original study."""

from study_head_zones import (
    ROOT,
    CASES,
    dest,
    mesh,
    evidence,
    stitch,
    json,
    np,
    shutil,
    digest,
)
from app.material_regions import complete_hat
from compare_painted_levels import known_cameras, SurfaceRenderer, rgba_image
from PIL import Image, ImageDraw, ImageFont

run = dest.parent / "materials-v1"
images = ROOT / "docs/images/materials"
images.mkdir(exist_ok=True, parents=True)
probe = (0.05, 0.15, 0.35, 0.55, 0.65, 0.85, 0.95)
report = {}
for k, ident in CASES.items():
    prior = dest / k / "product"
    out = run / k / "product"
    out.mkdir(parents=True, exist_ok=True)
    for file in ["model-high.glb", "observations.json"]:
        shutil.copyfile(prior / file, out / file)
    obs = json.loads((out / "observations.json").read_text())
    plan = evidence(ROOT / "data/models" / ident / "references", obs["head_zones"])
    meta = json.loads((prior / "metadata.json").read_text())
    report[k] = []
    for row in meta["lods"]:
        file = row["file"]
        m = mesh(prior, file)
        result = complete_hat(m, plan)
        if result["applied"]:
            m.export(out / file)
        else:
            shutil.copyfile(prior / file, out / file)
            assert digest(prior / file) == digest(out / file)
        old, new = mesh(prior, file), mesh(out, file)
        np.testing.assert_array_equal(old.faces, new.faces)
        np.testing.assert_allclose(old.visual.uv, new.visual.uv, atol=1e-7)
        low = old.vertices[:, 1] < old.bounds[1, 1] - 0.23 * old.extents[1]
        np.testing.assert_array_equal(old.vertices[low], new.vertices[low])
        new.visual.material.baseColorTexture.save(out / row["texture"])
        row["head_details"]["materials"] = result
        if result["applied"]:
            a, b = [stitch(obj, plan, probe) for obj in (old, new)]
            assert all(b[q] <= a[q] for q in ["mean", "p95"])
            assert all(b["regions"][key] <= v for key, v in a["regions"].items())
            result.update(before=a, after=b)
        print(k, file, result, flush=True)
        report[k].append(result)
    (out / "metadata.json").write_text(json.dumps(meta))
(run / "report.json").write_text(json.dumps(report, indent=2))
prior = dest / "fisher/product"
canvas = Image.new("RGB", (800, 828), "#162438")
draw = ImageDraw.Draw(canvas)
font = ImageFont.truetype("arialbd.ttf", 24)
for i, directory in enumerate([prior, run / "fisher/product"]):
    draw.text(
        (200 + i * 400, 27), ["Antes", "Atual"][i], font=font, anchor="mm", fill="white"
    )
    for j, (role, file) in enumerate(
        [
            ("front", "model.glb"),
            ("back_left", "model.glb"),
            ("left", "model.glb"),
            ("back_left", "model-lod1.glb"),
        ]
    ):
        renderer = SurfaceRenderer(mesh(directory, file))
        try:
            im = rgba_image(
                renderer.render(known_cameras(mesh(prior, file))[role][1], 1120)
            )
        finally:
            renderer.close()
        top = im.getchannel("A").getbbox()[1] - 5
        tile = im.crop((362, top, 758, top + 188))
        x, y = 2 + i * 400, 54 + j * 193
        draw.rectangle((x, y, x + 395, y + 187), fill="#354961")
        canvas.paste(tile, (x, y), tile)
canvas.save(images / "compare.png")
