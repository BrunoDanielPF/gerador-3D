"""Freeze reference pixels and production profiles before the first inference."""

import hashlib
import json
import sys
import uuid

from PIL import Image, ImageDraw, ImageEnhance, ImageFont

if __package__:
    from .beta_sources import HOME, ROOT, GROUPS, cases, sha
else:
    from beta_sources import HOME, ROOT, GROUPS, cases, sha
sys.path.insert(0, str(ROOT))
from app.models3d import Reconstruction
from app.reference_sheet import REFERENCE_ROLES

MANIFEST = ROOT / "docs/beta-v1.json"
WORKER = ROOT / "scripts/reconstruct_multiview.py"


def version():
    h = hashlib.sha256()
    for path in [WORKER, *sorted((ROOT / "app").rglob("*.py"))]:
        h.update(path.relative_to(ROOT).as_posix().encode())
        h.update(hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).digest())
    return h.hexdigest()


def profile(row):
    key = row["id"]
    wheels = key.startswith("cars__") or key in {
        "publictransport__Ambulance",
        "publictransport__Bus",
        "publictransport__SchoolBus",
    }
    return Reconstruction(
        asset_id=str(uuid.uuid5(uuid.NAMESPACE_URL, row["source"])),
        name=key,
        engine="hunyuan-mv",
        export_mode="game",
        triangles=12000,
        texture_resolution=1024,
        coherent_parts=False,
        preserve_topology=True,
        regional_head=True,
        head_details=True,
        regional_projection=True,
        adaptive_paint=True,
        diagonal_views=True,
        part_geometry=True,
        frontal_owner=True,
        full_lod_texture=True,
        body_seams=True,
        wheel_atlas=wheels,
        animated_parts=wheels or row["category"] == "humanos",
    ).model_dump()


def pack(atlas):
    if atlas.size != (3072, 1536) or atlas.mode != "RGBA":
        raise ValueError("Invalid atlas")
    sheet = Image.new("RGB", (2048, 1216), "white")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default(size=23)
    for i, label in enumerate(REFERENCE_ROLES):
        x, y = i % 4, i // 4
        tile = atlas.crop((768 * x, 768 * y, 768 * x + 768, 768 * y + 768))
        bounds = tile.getchannel("A").point(lambda v: 255 if v > 127 else 0).getbbox()
        if not bounds or min(bounds[:2]) < 2 or max(bounds[2:]) > 766:
            raise ValueError(f"Empty or clipped {label}")
        tile = tile.crop(bounds)
        if min(tile.size) < 10:
            raise ValueError(f"Too small {label}")
        scale = 450 / max(tile.size)
        tile = tile.resize(
            tuple(round(v * scale) for v in tile.size), Image.Resampling.LANCZOS
        )
        sheet.paste(
            ImageEnhance.Brightness(tile.convert("RGB")).enhance(0.85),
            (x * 512 + 256 - tile.width // 2, y * 608 + 256 - tile.height // 2),
            tile,
        )
        draw.rectangle(
            (x * 512, y * 608 + 512, x * 512 + 511, y * 608 + 607), fill="#eeeeee"
        )
        draw.text(
            (x * 512 + 256, y * 608 + 560), label, fill="black", anchor="mm", font=font
        )
    return sheet


def signature(im):
    return hashlib.sha256(im.convert("RGB").resize((128, 64)).tobytes()).hexdigest()


def validate(rows):
    catalog = {c["id"]: c for c in cases()}
    if len(rows) != 100 or {r["id"] for r in rows} != set(catalog):
        raise ValueError("Invalid catalog")
    for key in ("mesh_sha256", "sheet_sha256", "pixels"):
        if len({r[key] for r in rows}) != 100:
            raise ValueError("Duplicate " + key)
    for cat in GROUPS:
        if sum(r["category"] == cat for r in rows) != 20:
            raise ValueError("Invalid category count")
    for row in rows:
        if not catalog[row["id"]].items() <= row.items() or row["request"] != profile(
            row
        ):
            raise ValueError("Changed case " + row["id"])


def freeze():
    if MANIFEST.exists() or (HOME / "jobs").exists():
        raise FileExistsError("Already frozen")
    rows = json.loads((HOME / "sources.json").read_text())
    old = set()
    for glob in ("assets/*.png", "models/*/source.png", "experiments/*/*sheet*.png"):
        for p in (ROOT / "data").glob(glob):
            with Image.open(p) as im:
                old.add(signature(im))
    sheets = HOME / "sheets"
    sheets.mkdir(exist_ok=True)
    preview = Image.new("RGB", (1200, 1200), "white")
    for i, row in enumerate(rows):
        key = row["id"]
        if sha(HOME / "source" / (key + ".glb")) != row["mesh_sha256"]:
            raise ValueError(key)
        with Image.open(HOME / "renders" / (key + ".png")) as atlas:
            sheet = pack(atlas)
        target = sheets / (key + ".png")
        sheet.save(target)
        row.update(
            pixels=signature(sheet), sheet_sha256=sha(target), request=profile(row)
        )
        if row["pixels"] in old:
            raise ValueError(key)
        preview.paste(
            sheet.crop((512, 0, 1024, 512)).resize(
                (120, 120), Image.Resampling.LANCZOS
            ),
            (120 * (i % 10), 120 * (i // 10)),
        )
    validate(rows)
    preview.save(ROOT / "docs/images/amostra-beta.png")
    with MANIFEST.open("x", encoding="utf8") as f:
        json.dump(
            dict(generator=version(), roles=REFERENCE_ROLES, required=85, cases=rows),
            f,
            indent=2,
        )
        f.write("\n")
    print(len(rows), "sheets checked against", len(old), "previous inputs")


if __name__ == "__main__":
    freeze()
