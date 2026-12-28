"""Compare coverage-aware repairs on copies of finished GLBs. Never modify inputs."""

from pathlib import Path
import sys
import json
import shutil
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import trimesh
from scipy.ndimage import distance_transform_edt
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.texturing import rasterize_uv, SurfaceRenderer
from app.coherent_control import known_cameras, ANGLES
from app.local_paint import recorded_paint_masks
from app.geodesic_paint import complete
from app.regional_projection import assess
from private_studio.paint import supported, select_repair

if __package__:
    from .beta_paint_control import FALLBACK, ROOT, CONTROLS
else:
    from beta_paint_control import FALLBACK, ROOT, CONTROLS


def extend(mesh, ids, rgb, seen, limit=0.16):
    """Propagate on welded face adjacency with crease costs and part barriers."""
    v, idx = np.unique(mesh.vertices, axis=0, return_inverse=True)
    geom = trimesh.Trimesh(v, idx.ravel()[mesh.faces], process=False)
    n = len(mesh.faces)
    labels = np.asarray(
        mesh.vertex_attributes.get("_PART_ID", np.zeros(len(mesh.vertices)))
    ).reshape(-1)[mesh.faces]
    if np.any(labels != labels[:, :1]):
        raise ValueError("Mixed parts")
    a, b = geom.face_adjacency.T
    dot = (geom.face_normals[a] * geom.face_normals[b]).sum(1).clip(-1, 1)
    valid = (labels[a, 0] == labels[b, 0]) & (dot > -0.05)
    a, b, dot = a[valid], b[valid], dot[valid]
    c = geom.triangles_center
    cost = (
        np.linalg.norm(c[a] - c[b], axis=1) / geom.extents.max() * (1 + 3 * (1 - dot))
    )
    graph = coo_matrix((cost, (a, b)), shape=(n, n)).tocsr()
    counts = np.bincount(ids[seen], minlength=n)
    sources = np.flatnonzero(counts)
    out = rgb.copy()
    if not len(sources):
        return out, np.zeros(len(ids), bool)
    means = np.zeros((n, 3))
    np.add.at(means, ids[seen], rgb[seen])
    means /= np.maximum(counts[:, None], 1)
    dist, _, origin = dijkstra(
        graph,
        indices=sources,
        directed=False,
        min_only=True,
        return_predecessors=True,
        limit=limit,
    )
    fill = (~seen) & np.isfinite(dist[ids])
    out[fill] = means[origin[ids[fill]]]
    return out, fill


def select_files(folder, output, stem, result):
    selected = select_repair(result["scores"])
    result["selected"] = selected
    file = (
        folder / (stem + ".glb")
        if selected == "original"
        else output / (stem + "-" + selected + ".glb")
    )
    approved = output / "guarded"
    approved.mkdir(exist_ok=True)
    shutil.copyfile(file, approved / (stem + ".glb"))
    (output / (stem + ".json")).write_text(json.dumps(result, indent=2))


def trial(folder, output, stem="model"):
    output.mkdir(parents=True, exist_ok=True)
    mesh = trimesh.load(folder / (stem + ".glb"), force="mesh", process=False)
    tex = np.asarray(mesh.visual.material.baseColorTexture.convert("RGB"))[::-1].copy()
    with Image.open(folder / "diagnostics" / (stem + "-conflicts.png")) as im:
        seen, missing, protected = recorded_paint_masks(
            np.asarray(im.convert("RGB"))[::-1]
        )
    pos, norm = rasterize_uv(
        mesh,
        mesh.faces,
        mesh.visual.uv,
        np.arange(len(mesh.vertices)),
        len(tex),
        record_faces=True,
    )
    surface = pos[:, :, 3] > 0.5
    ids = np.rint(norm[surface, 3] - 1).astype(int)
    rgb = tex[surface].astype(float)
    observed = (seen & ~protected)[surface]
    target = (missing & ~protected)[surface] & np.all(rgb == FALLBACK, axis=1)
    dist, nearest = distance_transform_edt(~surface, return_indices=True)

    def texture(colors, changed):
        image = tex.copy()
        change = np.zeros_like(surface)
        change[surface] = changed
        image[change] = np.rint(colors[changed]).astype("uint8")
        gutter = (
            (~surface)
            & (dist <= 8)
            & change[tuple(nearest)]
            & np.all(image == FALLBACK, axis=2)
        )
        image[gutter] = image[nearest[0, gutter], nearest[1, gutter]]
        assert np.array_equal(image[surface][~target], rgb[~target])
        return Image.fromarray(image[::-1])

    candidates = {"original": Image.fromarray(tex[::-1])}
    local, ok = complete(mesh, ids, observed, rgb)
    candidates["local"] = texture(local, ok & target)
    broad, reach = extend(mesh, ids, rgb, observed)
    broad[ok] = local[ok]
    candidates["surface"] = texture(broad, (reach | ok) & target)
    refs = {}
    for role in ANGLES:
        with Image.open(folder / "references" / (role + ".png")) as im:
            refs[role] = np.array(im.convert("RGBA").resize((512, 512)))
    repair, accepted = supported(
        mesh, refs, pos[surface, :3], norm[surface, :3], target, broad
    )
    candidates["supported"] = texture(repair, accepted)
    combined = broad.copy()
    combined[accepted] = repair[accepted]
    candidates["combined"] = texture(combined, target & (reach | ok | accepted))
    scores = assess(mesh, refs, candidates, {}, {})
    result = dict(
        combined=int((target & (reach | ok | accepted)).sum()),
        supported=int(accepted.sum()),
        gaps=int(target.sum()),
        local=int((target & ok).sum()),
        surface=int((target & (ok | reach)).sum()),
        scores={k: v.tolist() for k, v in scores.items()},
    )

    for key, image in candidates.items():
        if key == "original":
            continue
        mesh.visual.material.baseColorTexture = image
        path = output / (stem + "-" + key + ".glb")
        mesh.export(path)
        copy = trimesh.load(path, force="mesh", process=False)
        assert np.array_equal(copy.vertices, mesh.vertices) and np.array_equal(
            copy.faces, mesh.faces
        )
        assert np.array_equal(copy.visual.uv, mesh.visual.uv)
        assert np.array_equal(
            np.asarray(copy.visual.material.baseColorTexture), np.asarray(image)
        )
    select_files(folder, output, stem, result)
    print(
        output.name,
        stem,
        result["supported"],
        result["local"],
        result["surface"],
        {k: v.mean(0).round(4).tolist() for k, v in scores.items()},
        flush=True,
    )
    return result


PILOT = {
    "animatedmen__Male_Casual": "front_left",
    "farmanimal__Cow": "back_right",
    "cars__Cop": "front_left",
    "furniture__Bed": "back_left",
    "cutemonsters__Alien": "front_right",
}


def board(
    output,
    rows,
    variant="model-combined.glb",
    title="Teste combinado",
    destination="beta-superficie.png",
):
    width, height = 300, 236
    sheet = Image.new("RGB", (width * 3, height * len(rows) + 56), "#f2f5f9")
    draw = ImageDraw.Draw(sheet)
    draw.rectangle((0, 0, width * 3, 55), fill="#20334b")
    for i, name in enumerate(["Entrada", "GLB original", title]):
        draw.text(
            (width * i + width // 2, 28),
            name,
            anchor="mm",
            font=ImageFont.load_default(21),
            fill="white",
        )
    for j, (key, role) in enumerate(rows.items()):
        folder = ROOT / "data/experiments/beta-v1/jobs" / key
        with Image.open(folder / "source.png") as ref:
            idx = list(ANGLES).index(role)
            x, y = idx % 4 * 512, idx // 4 * 608
            tile = ref.crop((x, y, x + 512, y + 512))
            box = Image.fromarray(
                np.uint8(np.min(np.asarray(tile), axis=2) < 245) * 255
            ).getbbox()
            tiles = [tile.crop(box)]
        for path in (folder / "model.glb", output / key / variant):
            mesh = trimesh.load(path, force="mesh", process=False)
            rr = SurfaceRenderer(mesh)
            try:
                rgba = rr.render(known_cameras(mesh)[role][1], 768)
            finally:
                rr.close()
            image = Image.fromarray(np.uint8(np.clip(rgba * 255, 0, 255)))
            tiles.append(image.crop(image.getbbox()))
        for i, tile in enumerate(tiles):
            tile.thumbnail((width - 20, height - 20), Image.Resampling.LANCZOS)
            x, y = width * i, height * j + 56
            draw.rectangle((x + 1, y + 1, x + width - 2, y + height - 2), fill="white")
            sheet.paste(
                tile,
                (x + (width - tile.width) // 2, y + (height - tile.height) // 2),
                tile if tile.mode == "RGBA" else None,
            )
    sheet.save(ROOT / "docs/images" / destination)


if __name__ == "__main__":
    output = ROOT / "data/experiments/surface-repair"
    for name, key in CONTROLS.items():
        for stem in ["model", "model-lod1", "model-lod2"]:
            trial(ROOT / "data/models" / key, output / name, stem)
    if "--pilot" in sys.argv:
        for key in PILOT:
            trial(ROOT / "data/experiments/beta-v1/jobs" / key, output / key)
        board(output, PILOT)
