"""Reopen the actual GLBs and publish before/after and independent component renders."""

from fit_whole_parts import run, prior, keys, baseline, render
from study_volumes_v2 import combine, buffers, read_parts, metrics
from study_component_depth import ROOT
import json
import zipfile
import numpy as np
import trimesh
import pygltflib as gl
from PIL import Image, ImageDraw, ImageFont

docs = ROOT / "docs/images/whole-parts"
titles = dict(
    cat="Gato",
    capy="Capivara",
    tricycle="Triciclo",
    fisher="Pescador",
    owl="Coruja",
    seal="Foca",
    bear="Urso",
    rabbit="Coelho",
    radio="Rádio",
    robot="Robô",
    chest="Baú",
)


def image(a):
    return Image.fromarray(a if a.dtype == np.uint8 else np.uint8(a.clip(0, 1) * 255))


def board(rows, head, path):
    w, h = 310, 272
    out = Image.new("RGB", (w * len(head), 48 + h * len(rows)), "#122235")
    pen = ImageDraw.Draw(out)
    font = ImageFont.truetype("arialbd.ttf", 21)
    for i, title in enumerate(head):
        pen.text((w * i + w // 2, 24), title, font=font, anchor="mm", fill="white")
    for j, (label, frames) in enumerate(rows):
        bounds = np.array([im.getbbox() for im in frames])
        box = (*bounds[:, :2].min(0), *bounds[:, 2:].max(0))
        for i, im in enumerate(frames):
            im = im.crop(box)
            im.thumbnail((w - 14, h - 44), Image.Resampling.LANCZOS)
            out.paste(
                im,
                (i * w + (w - im.width) // 2, 48 + j * h + (h - 44 - im.height) // 2),
                im,
            )
        pen.text(
            (out.width // 2, 48 + (j + 1) * h - 23),
            label,
            font=font,
            anchor="mm",
            fill="#6cf2cd",
        )
    out.save(docs / path)


def verify(k, archive):
    folder = run / k
    src = prior / k / "result.glb"
    dst = folder / "result.glb"
    items = json.loads((folder / "pieces.json").read_text())
    pieces = []
    for i, info in enumerate(items):
        part = trimesh.load(folder / info["file"], force="mesh", process=False)
        assert part.is_volume and part.body_count == 1
        pieces.append(part)
        archive.write(
            folder / info["file"], k + "/parts/" + str(i) + "-" + info["label"] + ".glb"
        )
    archive.write(dst, k + "/result.glb")
    archive.write(folder / "pieces.json", k + "/pieces.json")
    obj, _, cams, _, _ = baseline(k)
    with np.load(prior / k / "frames.npz") as z:
        refs = {r: z["ref_" + r] for r in cams}
        old = {r: z["new_" + r] for r in cams}
    changed = src.read_bytes() != dst.read_bytes()
    painted = changed and obj.visual.kind == "texture"
    new = old
    if changed and not painted:
        assert json.loads((folder / "swap.json").read_text())
        new = render(trimesh.load(dst, force="mesh", process=False), cams, 640)
        archive.write(folder / "swap.json", k + "/swap.json")
    if painted:
        assert obj.visual.kind == "texture"
        a, b = [gl.GLTF2.load(str(f)) for f in (src, dst)]
        assert (
            json.loads(a.to_json())["meshes"] == json.loads(b.to_json())["meshes"]
            and a.nodes == b.nodes
            and a.animations == b.animations
            and a.skins == b.skins
        )
        assert b.binary_blob().startswith(a.binary_blob())
        obj.visual.material.baseColorTexture = next(
            iter(trimesh.load(dst, force="scene", process=False).geometry.values())
        ).visual.material.baseColorTexture
        raw = buffers(obj, cams, 640)
        extra = read_parts(dst, True)
        new = (
            combine(raw, buffers(trimesh.util.concatenate(extra), cams, 640))[0]
            if extra
            else raw[0]
        )
        m, n = metrics(old, refs), metrics(new, refs)
        assert np.array_equal(m[:, 0], n[:, 0]) and (n[:, 1] <= m[:, 1]).all()
        archive.write(folder / "paint.json", k + "/paint.json")
        print(k, "RGB", m.mean(0)[1], n.mean(0)[1], flush=True)
    print(k, len(pieces), flush=True)
    if pieces:
        r = "front_left"
        iso = render(trimesh.util.concatenate(pieces), {r: cams[r]}, 640)[r]
        extracted.append(
            (
                titles[k] + "   •   " + str(len(pieces)) + " volumes",
                [image(refs[r]), image(new[r]), image(iso)],
            )
        )
    if painted:
        # Fixed-size detail crop centred on the highest local absolute change.
        from scipy.ndimage import uniform_filter

        changes = {
            r: uniform_filter(
                np.abs(old[r][:, :, :3] - new[r][:, :, :3]).mean(2), size=112
            )
            for r in cams
        }
        r = max(cams, key=lambda r: changes[r].max())
        y, x = np.unravel_index(changes[r].argmax(), changes[r].shape)
        x, y = np.clip([x, y], 84, 556)
        box = (x - 84, y - 84, x + 84, y + 84)
        fields = [
            image(t[r]).crop(box).resize((310, 310), Image.Resampling.LANCZOS)
            for t in (refs, old, new)
        ]
        details.append((titles[k], fields))


if __name__ == "__main__":
    docs.mkdir(parents=True, exist_ok=True)
    extracted = []
    details = []
    with zipfile.ZipFile(run / "modelos.zip", "w", zipfile.ZIP_DEFLATED) as archive:
        for k in keys:
            verify(k, archive)
    with zipfile.ZipFile(run / "modelos.zip") as archive:
        assert archive.testzip() is None
    for group, name in [
        (set(["cat", "capy", "tricycle", "fisher"]), "ilustracoes"),
        (set(["owl", "seal", "rabbit", "bear"]), "controles"),
    ]:
        board(
            [
                row
                for row in extracted
                if row[0].split("   ")[0] in {titles[k] for k in group}
            ],
            ["Referência", "Modelo atual", "Peças isoladas"],
            name + ".png",
        )
    if details:
        board(details, ["Referência", "Antes", "Depois"], "pintura.png")
