"""Choose one observed image for a compact contrast mark across UV cuts."""

import cv2
import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt
from app.texturing import rasterize_uv, SurfaceRenderer


def marks(frame):
    if frame.shape != (512, 512, 4):
        raise ValueError("Expected aligned RGBA crop")
    rgb = frame[:, :, :3]
    valid = frame[:, :, 3] > 235
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (81, 81))
    # Fill isolated dark patterns in each channel, with transparent space excluded.
    channel = rgb.copy()
    channel[~valid] = 0
    diff = cv2.morphologyEx(channel, cv2.MORPH_BLACKHAT, kernel)
    binary = valid & ((diff.max(2) > 58) | (rgb.max(2) < 38))
    n, labels, stats, centers = cv2.connectedComponentsWithStats(binary.astype("uint8"))
    candidates = []
    for i in range(1, n):
        x, y, w, h, area = map(int, stats[i])
        if (
            min(w, h) < 8
            or max(w, h) > 100
            or min(w, h) < 0.53 * max(w, h)
            or area < 0.46 * w * h
        ):
            continue
        local = labels == i
        ring = (
            cv2.dilate(local.astype("uint8"), np.ones((11, 11), "uint8")) > 0
        ) & ~local
        if (valid[ring]).mean() < 0.55:
            continue
        surround = np.median(rgb[ring & valid], 0)
        mid = np.median(rgb[local], 0)
        if np.max(surround - mid) < 70:
            continue
        candidates.append((centers[i], np.array([w, h]), area))
    return candidates


def owners(items):
    selected = []
    for mark in sorted(items, key=lambda v: -v["area"]):
        if any(
            np.linalg.norm(mark["xyz"] - k["xyz"])
            < 1.5 * max(mark["scale"], k["scale"])
            for k in selected
        ):
            continue
        for other in items:
            if other["role"] == mark["role"] or mark["ray"] @ other["ray"] < 0.4:
                continue
            if not (0.45 < other["scale"] / mark["scale"] < 1.8):
                continue
            if np.max(abs(mark["color"] - other["color"])) > 45:
                continue
            if np.linalg.norm(other["xyz"] - mark["xyz"]) < 0.8 * mark["scale"]:
                selected.append(mark)
                break
    return selected


def pairs(items, confirmed):
    # Only restore two existing observations. Never reflect or invent pixels.
    candidates = []
    for i, a in enumerate(items):
        for b in items[i + 1 :]:
            if a["role"] != b["role"]:
                continue
            aw, ah = a["wh"]
            bw, bh = b["wh"]
            if max(aw / bw, bw / aw, ah / bh, bh / ah) > 1.28:
                continue
            x, y = a["center"]
            u, v = b["center"]
            if (
                abs(x + u - 511) > max(20, 0.5 * aw)
                or abs(y - v) > 0.3 * ah
                or abs(x - u) < 2 * aw
            ):
                continue
            if np.max(abs(a["color"] - b["color"])) > 30:
                continue
            if not any(
                np.linalg.norm(c["xyz"] - m["xyz"]) < 0.85 * m["scale"]
                for c in confirmed
                for m in [a, b]
            ):
                continue
            candidates.append((min(a["area"], b["area"]), [a, b]))
    if not candidates:
        return confirmed
    pair = max(candidates, key=lambda row: row[0])[1]
    return [dict(m, matched_pair=True) for m in pair] + [
        c
        for c in confirmed
        if all(
            np.linalg.norm(c["xyz"] - m["xyz"]) > 1.5 * max(c["scale"], m["scale"])
            for m in pair
        )
    ]


def tiny_pairs(frame):
    rgb = frame[:, :, :3]
    mask = (rgb.max(2) < 65) & (frame[:, :, 3] > 240)
    _, _, stats, centers = cv2.connectedComponentsWithStats(mask.astype("uint8"))
    result = []
    for i, (x, y, w, h, area) in enumerate(stats[1:], 1):
        if (
            y > 200
            or min(w, h) < 2
            or max(w, h) > 8
            or area < max(5, 0.45 * w * h)
            or min(x, y) < 3
        ):
            continue
        surround = rgb[y - 2 : y + h + 2, x - 2 : x + w + 2]
        if np.median(surround.mean(2)) < 80:
            continue
        for j, (u, v, a, b, n) in enumerate(stats[1:], 1):
            if (
                not 7 <= u - x <= 35
                or abs(y - v) > 2
                or min(a, b) < 2
                or max(a, b) > 8
                or n < max(5, 0.45 * a * b)
            ):
                continue
            if abs(w - a) > 2 or abs(h - b) > 2 or u - x < 2 * max(w, a):
                continue
            if np.median(rgb[v - 2 : v + b + 2, u - 2 : u + a + 2].mean(2)) < 80:
                continue
            result.append(
                [
                    (centers[i], np.array([w, h]), int(area)),
                    (centers[j], np.array([a, b]), int(n)),
                ]
            )
    return result


def tiny_match(cameras):
    candidates = {
        r: tiny_pairs(np.asarray(cameras[r][0]))
        for r in ("front", "front_left", "front_right")
    }
    matches = []
    for pair in candidates["front"]:
        a, b = pair
        if abs(a[0][0] + b[0][0] - 511) > 14:
            continue
        spacing = b[0][0] - a[0][0]
        if all(
            any(
                abs((d[0][0] - c[0][0]) - spacing * 0.707) < 3
                and abs(c[0][1] - a[0][1]) < 20
                and abs(c[0][0] - a[0][0]) < 35
                for c, d in candidates[r]
            )
            for r in ("front_left", "front_right")
        ):
            matches.append(pair)
    return matches[0] if len(matches) == 1 else []


def detect(mesh, cameras, paired=False, tiny=False):
    small = tiny_match(cameras) if tiny else []
    rr = SurfaceRenderer(mesh)
    items = []
    depths = {}
    try:
        for role, (image, _, matrix) in cameras.items():
            frame = np.asarray(image)
            spots = small if small and role == "front" else marks(frame)
            if not spots:
                continue
            depth = depths[role] = rr.render(matrix, 512, positions=True)
            scale = np.linalg.norm(matrix[0, :3]) * 256
            for center, wh, area in spots:
                x, y = np.rint(center).astype(int)
                if depth[y, x, 3] < 0.5:
                    continue
                d = int(min(wh) * 0.25)
                color = np.median(
                    frame[y - d : y + d + 1, x - d : x + d + 1, :3], axis=(0, 1)
                )
                items.append(
                    dict(
                        role=role,
                        xyz=depth[y, x, :3],
                        center=center,
                        wh=wh,
                        area=area,
                        scale=wh.max() / scale,
                        ray=-matrix[2, :3] / np.linalg.norm(matrix[2, :3]),
                        color=color,
                    )
                )
    finally:
        rr.close()
    if small and len([a for a in items if a["role"] == "front"]) == 2:
        return [
            dict(a, matched_pair=True) for a in items if a["role"] == "front"
        ], depths
    confirmed = owners(items)
    return (pairs(items, confirmed) if paired else confirmed), depths


def sample(frame, xy):
    return np.concatenate(
        [
            cv2.remap(
                frame,
                xy[i : i + 16000].astype("f").reshape(-1, 1, 2),
                None,
                cv2.INTER_LINEAR,
                borderMode=cv2.BORDER_REPLICATE,
            )[:, 0, :3]
            for i in range(0, len(xy), 16000)
        ]
    )


def existing_pair(frame, center, separation):
    # Allow vertical drift between a fitted reference and a previously painted pair.
    x, y = center
    for a, b in tiny_pairs(frame):
        gap = b[0][0] - a[0][0]
        mid = (a[0] + b[0]) * 0.5
        if (
            abs(mid[0] - x) < 0.35 * separation
            and abs(mid[1] - y) < 0.75 * separation
            and abs(gap - separation) < 0.3 * separation
        ):
            return True
    return False


def repair(mesh, cameras, base, paired=False, bridge=False, tiny=False, guard=True):
    selected, depths = detect(mesh, cameras, paired, tiny)
    if bridge:
        if len(selected) < 2 or not all(m.get("matched_pair") for m in selected[:2]):
            return base, []
        a, b = selected[:2]
        if (
            a["role"] != "front"
            or b["role"] != "front"
            or abs(a["center"][1] - b["center"][1]) > min(a["wh"][1], b["wh"][1]) * 0.3
            or abs(a["center"][0] + b["center"][0] - 511) > 20
        ):
            return base, []
        separation = abs(a["center"][0] - b["center"][0])
        if (
            not 2 * max(a["wh"][0], b["wh"][0])
            <= separation
            <= 7 * min(a["wh"][0], b["wh"][0])
        ):
            return base, []
        if guard and max(a["wh"].max(), b["wh"].max()) <= 8:
            painted = mesh.copy()
            painted.visual.material.baseColorTexture = base
            rr = SurfaceRenderer(painted)
            try:
                frame = np.rint(
                    rr.render(cameras["front"][2], 512).clip(0, 1) * 255
                ).astype("uint8")
            finally:
                rr.close()
            if existing_pair(frame, (a["center"] + b["center"]) / 2, separation):
                return base, []
        middle = dict(
            a,
            center=(a["center"] + b["center"]) / 2,
            xyz=(a["xyz"] + b["xyz"]) / 2,
            wh=np.array([separation * 0.9, max(a["wh"][1], b["wh"][1]) * 1.4]),
            scale=np.linalg.norm(a["xyz"] - b["xyz"]),
        )
        selected = [middle]
    if not selected:
        return base, []
    pos, norm = rasterize_uv(
        mesh, mesh.faces, mesh.visual.uv, np.arange(len(mesh.vertices)), base.width
    )
    surface = pos[:, :, 3] > 0.5
    tex = np.asarray(base)[::-1].copy()
    points = pos[surface, :3]
    normals = norm[surface, :3]
    rgb = tex[surface].astype(float)
    claimed = np.zeros(len(rgb), bool)
    stats = []
    for item in selected:
        role = item["role"]
        image, _, matrix = cameras[role]
        frame = np.asarray(image)
        radius = np.linalg.norm(points - item["xyz"], axis=1) / item["scale"]
        idx = np.flatnonzero((radius < 1.45) & ~claimed)
        uv = (points[idx] @ matrix[:2, :3].T + matrix[:2, 3]) * [256, -256] + 255.5
        x, y = np.rint(uv).astype(int).clip(0, 511).T
        depth = depths[role][y, x]
        dist = np.linalg.norm((uv - item["center"]) / item["wh"], axis=1)
        facing = normals[idx] @ item["ray"]
        valid = (
            (frame[y, x, 3] > 245)
            & (depth[:, 3] > 0.5)
            & (
                np.linalg.norm(depth[:, :3] - points[idx], axis=1)
                < mesh.extents.max() * 0.023
            )
            & (facing > 0.08)
        )
        use = np.flatnonzero(valid & (dist < 1.08))
        if not len(use):
            continue
        target = idx[use]
        values = sample(frame, uv[use])
        alpha = np.clip((1.08 - dist[use]) / 0.25, 0, 1)[:, None]
        rgb[target] += alpha * (values - rgb[target])
        claimed[target] = True
        stats.append(
            dict(
                role=role,
                center=item["center"].tolist(),
                size=item["wh"].tolist(),
                count=len(use),
            )
        )
    tex[surface] = np.rint(rgb).astype(np.uint8)
    dist, nearest = distance_transform_edt(~surface, return_indices=True)
    mask = np.zeros_like(surface)
    mask[surface] = claimed
    pad = (~surface) & (dist < 9) & mask[tuple(nearest)]
    tex[pad] = tex[nearest[0, pad], nearest[1, pad]]
    return Image.fromarray(tex[::-1]), stats
