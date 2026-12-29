"""Identify paired duplicate arc strokes in physical space across atlas seams."""

import cv2
import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
from app.texturing import rasterize_uv
from .eye_band import project


def arc(points, width):
    if len(points) < 10:
        return False
    centered = points - points.mean(0)
    horizontal = centered[:, [0, 2]]
    u = horizontal @ np.linalg.eigh(horizontal.T @ horizontal)[1][:, -1]
    v = centered[:, 1]
    size = np.ptp(u)
    if (
        not 0.61 * width < size < 1.65 * width
        or not 0.19 * size < np.ptp(v) < 0.64 * size
    ):
        return False
    u = (u - u.min()) / size
    if len(np.unique(u)) < 4:
        return False
    a, b, c = np.polyfit(u, v, 2)
    return bool(
        0.11 * size < a / 4 < 0.5 * size
        and 0.27 < -b / (2 * a) < 0.73
        and np.var(v - (a * u * u + b * u + c)) < 0.75 * np.var(v)
    )


def pairs(xyz, gray, eyes, width):
    span = eyes[1, 0] - eyes[0, 0]
    center = eyes.mean(0)
    x, y = (xyz[:, :2] - center).T / span
    roi = (abs(x) < 1.35) & (abs(y) < 0.62) & (xyz[:, 2] > 0)
    ink = np.flatnonzero(roi & (gray < 74))
    if len(ink) < 40 or len(ink) > 60000:
        return None
    # Bound the number of neighbours even for a dense or degenerate atlas.
    tree = cKDTree(xyz[ink])
    dist, j = tree.query(xyz[ink], k=24, distance_upper_bound=1.55)
    from scipy.sparse import coo_matrix

    rows, cols = np.nonzero(np.isfinite(dist))
    graph = coo_matrix(
        (np.ones(len(rows)), (rows, j[rows, cols])), shape=(len(ink),) * 2
    )
    n, labels = connected_components(graph, directed=False)
    sides = [[], []]
    for label in np.flatnonzero(np.bincount(labels) >= 10):
        ids = ink[labels == label]
        pts = xyz[ids]
        a, b, z = pts.mean(0)
        if (
            not 0.3 * span < abs(a - center[0]) < 1.17 * span
            or abs(b - center[1]) > 0.5 * span
        ):
            continue
        if arc(pts, width):
            sides[int(a > center[0])].append(ids)
    if any(len(s) != 2 for s in sides):
        return None
    central, outer = zip(
        *(sorted(s, key=lambda ids: abs(x[ids].mean())) for s in sides)
    )
    for pair in (central, outer):
        left, right = [xyz[i].mean(0) for i in pair]
        if (
            abs(left[0] + right[0] - 2 * center[0]) > 0.27 * span
            or np.max(abs(left[1:] - right[1:])) > 0.23 * span
        ):
            return None
    for a, b in zip(central, outer):
        p, q = xyz[a].mean(0), xyz[b].mean(0)
        if p[2] - q[2] < 0.12 * span or np.linalg.norm(p - q) < 0.85 * width:
            return None
    return central, outer


def erase(xyz, colors, ids, protected):
    tree = cKDTree(xyz[ids])
    dist = tree.query(xyz, distance_upper_bound=5.0)[0]
    mask = dist < 1.55
    if mask[protected].any():
        raise ValueError("Touching protected stroke")
    ring = (dist >= 1.8) & (dist < 5) & (colors.mean(1) > 90)
    if ring.sum() < 20:
        raise ValueError("No visible surrounding color")
    distance, idx = cKDTree(xyz[ring]).query(xyz[mask], k=16)
    if distance[:, 0].max() > 6:
        raise ValueError("Uncovered stroke")
    result = colors.copy()
    result[mask] = np.rint(np.median(colors[ring][idx], axis=1)).astype("uint8")
    return result


def transfer(xyz, gray, master, atlas_size):
    candidates = np.flatnonzero(gray < 110)
    result = []
    for pair in master:
        strokes = []
        for stroke in pair:
            distances = cKDTree(stroke).query(
                xyz[candidates], distance_upper_bound=4.0
            )[0]
            ids = candidates[distances < 4.0]
            if len(ids) < 6 or np.linalg.norm(xyz[ids].mean(0) - stroke.mean(0)) > 4:
                return None
            # Allow quantization only in the reverse check. Edited samples
            # must still be dark and within four units of the master stroke.
            radius = 4.0 + min(1.0, 512 / atlas_size)
            if np.mean(cKDTree(xyz[ids]).query(stroke)[0] < radius) < 0.78:
                return None
            strokes.append(ids)
        result.append(strokes)
    all_ids = np.concatenate([s for p in result for s in p])
    return result if len(np.unique(all_ids)) == len(all_ids) else None


def cleanup(mesh, group, matrix, transform, master=None):
    if not group or any(f["kind"] != "arc" for f in group["front"]):
        return None
    scale, offset = transform
    eyes = np.array([f["center"] for f in group["front"]]) * scale + offset
    width = np.mean([f["box"][2] for f in group["front"]]) * scale
    base = np.array(mesh.visual.material.baseColorTexture.convert("RGB"))[::-1]
    pos, _ = rasterize_uv(
        mesh, mesh.faces, mesh.visual.uv, np.arange(len(mesh.vertices)), len(base)
    )
    valid = pos[:, :, 3] > 0.5
    points = pos[valid, :3]
    xyz = np.c_[
        project(points, matrix), (points - mesh.bounds.mean(0)) @ (-matrix[2, :3]) * 256
    ]
    gray = cv2.cvtColor(base, cv2.COLOR_RGB2GRAY)[valid]
    found = (
        pairs(xyz, gray, eyes, width)
        if master is None
        else transfer(xyz, gray, master, len(base))
    )
    if not found:
        return None
    central, outer = found
    info = [[xyz[i].mean(0).tolist() for i in pair] for pair in found]
    local = np.flatnonzero(
        (np.abs(xyz[:, :2] - eyes.mean(0)) < 1.6 * (eyes[1, 0] - eyes[0, 0])).all(1)
        & (xyz[:, 2] > -10)
    )
    if not np.isin(np.concatenate([s for pair in found for s in pair]), local).all():
        return None
    ids = np.searchsorted(local, np.concatenate(central))
    other = np.searchsorted(local, np.concatenate(outer))
    colors = base[valid][local]
    _, nearest = distance_transform_edt(~valid, return_indices=True)
    results = {}
    for key, delete, keep in [
        ("central", other, ids),
        ("outer", ids, other),
        ("clean", np.r_[ids, other], np.array([], int)),
    ]:
        paint = erase(xyz[local], colors, delete, keep)
        revised = base.copy()
        coords = tuple(a[local] for a in np.nonzero(valid))
        revised[coords] = paint
        active = np.any(revised != base, axis=2)[tuple(nearest)]
        revised[active] = revised[tuple(nearest[:, active])]
        results[key] = Image.fromarray(revised[::-1])
    mid = []
    for a, b in zip(central, outer):
        center = (xyz[a].mean(0) + xyz[b].mean(0)) * 0.5
        mid.append(
            points[local[np.argmin(np.linalg.norm(xyz[local] - center, axis=1))]]
        )
    return results, info, mid, [[xyz[i] for i in pair] for pair in found]


def review(folder, group, output):
    from .silhouette import align
    from .drawn_eyes import render
    from app.asset_attributes import load_paint_mesh
    from PIL import ImageDraw, ImageFont

    if not group or any(f["kind"] != "arc" for f in group["front"]):
        return None
    mesh = load_paint_mesh(folder / "model.glb")
    width, height = mesh.visual.material.baseColorTexture.size
    if width != height or width > 2048:
        return None
    t = {}
    cameras = align(mesh, folder, 512, transforms=t)
    proposed = cleanup(mesh, group, cameras["front"][0], t["front"])
    if not proposed:
        return None
    variants, info, _, _ = proposed
    fixed = (cameras, t)
    rows = list(render(mesh, folder, group, fixed=fixed))
    versions = [[r[1] for r in rows], [r[2] for r in rows]]
    for label in ("central", "outer"):
        versions.append(
            [
                r[2]
                for r in render(
                    mesh, folder, group, fixed=fixed, texture=variants[label]
                )
            ]
        )
    from .eye_exposure import alternative
    import logging

    titles = ["Referência", "Original", "Par central", "Par lateral"]
    (folder / "forehead-alternative.glb").unlink(missing_ok=True)
    (folder / "eye-alternative.glb").unlink(missing_ok=True)
    try:
        revised = alternative(mesh, folder, group, fixed, rows, variants["clean"])
    except Exception:
        logging.exception("Eye alternative unavailable")
        revised = None
    errors = {}
    if revised:
        images, errors, preview = revised
        versions.append(images)
        titles.append("Reposicionado")
        if preview:
            versions.append(preview)
            titles.append("Testa ajustada")
    width = 280 * len(versions)
    sheet = Image.new("RGB", (width, 1060), "#eef3f7")
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("arial.ttf", 24)
    except OSError:
        font = ImageFont.load_default(22)
    draw.rectangle((0, 0, width, 56), fill="#183447")
    for col, title in enumerate(titles):
        draw.text((140 + 280 * col, 29), title, font=font, anchor="mm", fill="white")
    for i, title in enumerate(
        ["Frente", "Frente ¾ E", "Lateral E", "Lateral D", "Frente ¾ D"]
    ):
        if errors:
            error = errors[rows[i][0]]
            title += f"   ·   Olhos reposicionados, desvio médio de {error:.1f} px em 512 px".replace(
                ".", ","
            )
        boxes = rows[i][3]
        u, v = np.rint(np.mean(boxes[:, :2] + boxes[:, 2:] / 2, axis=0)).astype(int)
        draw.text(
            (width // 2, 77 + i * 200), title, font=font, anchor="mm", fill="#183447"
        )
        for col, version in enumerate(versions):
            pic = (
                Image.fromarray(version[i])
                .crop((u - 96, v - 54, u + 96, v + 54))
                .resize((276, 155), Image.Resampling.LANCZOS)
            )
            sheet.paste(pic, (2 + 280 * col, 98 + i * 200), pic)
    temp = output.with_suffix(".tmp")
    sheet.save(temp, format="PNG")
    temp.replace(output)
    return dict(centers=info, eye_error_px_512=errors)
