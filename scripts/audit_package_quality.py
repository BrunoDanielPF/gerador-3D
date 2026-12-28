"""Compare actual packaged master, static LODs and paint against eight references."""

from audit_paint import models, audit, known_cameras, SurfaceRenderer, frame, metrics
from app.model_job_state import read_verified_export
from PIL import Image, ImageDraw, ImageFont
from io import BytesIO
from zipfile import ZipFile
import numpy as np
import json
import sys
import trimesh

run = audit.parent / "body-seams-replay"
examples = {
    "chest": "front_left",
    "cat": "front_left",
    "capy": "back_left",
    "fisher": "front_right",
}


def board(keys):
    labels = ("Referência", "Mestre 3D", "Principal", "LOD 2")
    width = 320
    sheet = Image.new("RGB", (width * 4, 64 + width * len(keys)), "#142435")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.truetype("arialbd.ttf", 26)
    for col, label in enumerate(labels):
        draw.text(
            (width * col + width // 2, 32),
            label,
            font=font,
            anchor="mm",
            fill="#dbf5ff",
        )
    for i, key in enumerate(keys):
        with Image.open(run / (key + ".png")) as row:
            sheet.paste(row, (0, 64 + width * i))
    sheet.save(models.parents[1] / "docs/images/qualidade-pacote.png")


def load_mesh(archive, name):
    obj = trimesh.load(
        BytesIO(archive.read(name)), file_type="glb", force="mesh", process=False
    )
    if not len(obj.faces) or not np.isfinite(obj.vertices).all():
        raise ValueError(name)
    return obj


def render(obj, cams, clay=False):
    renderer = SurfaceRenderer(obj, clay=clay)
    try:
        return {
            r: Image.fromarray(np.uint8(renderer.render(mat, 512).clip(0, 1) * 255))
            for r, (_, mat) in cams.items()
        }
    finally:
        renderer.close()


def audit_case(key):
    folder = models / (run / (key + ".txt")).read_text().strip()
    meta = read_verified_export(folder)
    assert meta["settings"]["body_seams"] and len(meta["lods"]) == 3
    assert meta["motion"]["accepted"]
    with ZipFile(folder / "godot-asset.zip") as z:
        assert json.loads(z.read("metadata.json")) == meta
        master = load_mesh(z, meta["high_mesh"])
        cameras = known_cameras(master)
        shape = render(master, cameras, True)
        levels = []
        for lod in meta["lods"]:
            obj = load_mesh(z, lod["file"])
            assert len(obj.faces) == lod["triangles"]
            atlas = Image.open(BytesIO(z.read(lod["texture"]))).convert("RGB")
            np.testing.assert_array_equal(
                atlas, np.asarray(obj.visual.material.baseColorTexture.convert("RGB"))
            )
            levels.append(render(obj, cameras))
        for item in meta["motion"]["levels"]:
            assert z.read(item["file"]) == (folder / item["file"]).read_bytes()
    rows = {}
    for role, base in shape.items():
        box = base.getchannel("A").point(lambda x: 255 if x > 127 else 0).getbbox()
        with Image.open(folder / "references" / (role + ".png")) as ref:
            ref = frame(ref.convert("RGBA"))
        mask = np.asarray(frame(base, box))[:, :, 3] > 127
        target = np.asarray(ref)[:, :, 3] > 127
        samples = [frame(level[role], box) for level in levels]
        if role == examples[key]:
            strip = Image.new("RGB", (1280, 320), "#142435")
            for col, item in enumerate(
                [ref, frame(base, box), samples[0], samples[-1]]
            ):
                tile = item.resize((320, 320), Image.Resampling.LANCZOS)
                strip.paste(tile, (col * 320, 0), tile)
            strip.save(run / (key + ".png"))
        values = metrics([ref, *samples])
        for sample, row in zip(samples, values):
            level_mask = np.asarray(sample)[:, :, 3] > 127
            row["master_iou"] = float(
                (mask & level_mask).sum() / (mask | level_mask).sum()
            )
        rows[role] = dict(
            master_reference_iou=float((mask & target).sum() / (mask | target).sum()),
            levels=values,
        )
    summary = {
        field: np.mean(
            [[lod[field] for lod in row["levels"]] for row in rows.values()], axis=0
        )
        .round(6)
        .tolist()
        for field in values[0]
    }
    summary["master_reference_iou"] = float(
        np.mean([row["master_reference_iou"] for row in rows.values()])
    )
    report = dict(
        summary=summary, views=rows, seams=[lod["body_seams"] for lod in meta["lods"]]
    )
    (run / (key + ".json")).write_text(json.dumps(report, indent=2, allow_nan=False))
    print(key, summary, flush=True)


if __name__ == "__main__":
    for key in sys.argv[1:] or ("chest", "cat", "capy", "fisher"):
        audit_case(key)
    if len(sys.argv) == 1:
        board(["fisher", "chest", "cat", "capy"])
