"""Find repeated drawn eye strokes in the original 512px reference crops."""

from itertools import combinations
import cv2
import numpy as np

ROLES = ("front", "front_left", "left", "right", "front_right")


def marks(image, profile=False):
    if image.shape != (512, 512, 4):
        raise ValueError("Expected a 512px RGBA crop")
    valid = image[:, :, 3] > 225
    if not valid.any():
        return []
    yy, _ = np.nonzero(valid)
    height = np.ptp(yy)
    gray = cv2.cvtColor(image, cv2.COLOR_RGBA2GRAY)
    _, labels, stats, centers = cv2.connectedComponentsWithStats(
        ((gray < 74) & valid).astype("uint8")
    )
    features = []
    for idx, (x, y, w, h, n) in enumerate(stats[1:].tolist(), 1):
        if not (
            2 <= w <= 39
            and 3 <= h <= 22
            and n >= 10
            and 0.07 * height < y - yy.min() < 0.56 * height
            and min(x, y) > 4
            and max(x + w, y + h) < 508
        ):
            continue
        area = np.s_[y - 4 : y + h + 4, x - 4 : x + w + 4]
        local = labels[area] == idx
        ring = (
            cv2.dilate(local.astype("uint8"), np.ones((7, 7), "uint8")).astype(bool)
            & ~local
        )
        enough = 0.75 if profile else 0.95
        if (
            valid[area][ring].mean() < enough
            or np.median(gray[area][ring & valid[area]]) < 110
        ):
            continue
        kind = "other"
        if w >= 8 and 1.55 * h <= w <= 4.8 * h and 0.22 * w * h <= n <= 0.78 * w * h:
            row, col = np.nonzero(local)
            a = col - 4
            edges = [
                row[a <= 0.23 * w],
                row[a >= 0.77 * w],
                row[(a >= 0.35 * w) & (a <= 0.65 * w)],
            ]
            if (
                all(len(e) > 0 for e in edges)
                and min(np.mean(e) for e in edges[:2]) - np.mean(edges[2]) >= 0.18 * h
            ):
                trace = np.bincount(a, weights=row) / np.bincount(a)
                fit = np.polyval(np.polyfit(np.arange(w), trace, 2), np.arange(w))
                if np.std(trace - fit) < 0.10 * h:
                    kind = "arc"
        if 0.20 * h <= w <= 0.8 * h and n >= 0.55 * w * h and h >= 6:
            kind = "dot"
        features.append(dict(kind=kind, center=centers[idx].tolist(), box=[x, y, w, h]))
    return features


def brow(feature, items):
    x, y = feature["center"]
    h = feature["box"][3]
    return any(
        abs(c["center"][0] - x) < h
        and 0.6 * h < y - c["center"][1] < 1.8 * h
        and c["box"][2] > 1.3 * c["box"][3]
        for c in items
    )


def detect(refs):
    front = marks(refs["front"])
    candidates = [item for item in front if item["kind"] != "other"]
    # Avoid a combinatorial search on repeated patterns and ornamentation.
    if not 2 <= len(candidates) <= 16:
        return None
    sides = {
        role: marks(refs[role], profile=role in ("left", "right")) for role in ROLES[1:]
    }
    matches = []
    for a, b in combinations(candidates, 2):
        if a["kind"] != b["kind"]:
            continue
        p, q = sorted((a, b), key=lambda m: m["center"][0])
        x, y = p["center"]
        u, v = q["center"]
        w, h = p["box"][2:]
        r, s = q["box"][2:]
        if not (
            max(15, 2.15 * max(w, r)) <= u - x <= 120
            and abs(y - v) <= 0.4 * max(h, s)
            and max(w / r, r / w, h / s, s / h) <= 1.38
        ):
            continue
        if a["kind"] == "dot" and not all(brow(item, front) for item in (a, b)):
            continue
        center = (x + u) * 0.5
        if abs(center - 256) > 85:
            continue
        group = {"front": [p, q]}
        for role in ROLES[1:]:
            items = []
            for f in sides[role]:
                cx, cy = f["center"]
                fw, fh = f["box"][2:]
                if f["kind"] != a["kind"] or not (
                    0.38 * w <= fw <= 1.65 * w and 0.55 * h <= fh <= 1.5 * h
                ):
                    continue
                if abs(cy - (y + v) * 0.5) <= max(12, 1.55 * h) and abs(
                    cx - center
                ) < 1.45 * (u - x):
                    items.append(f)
            if not 1 <= len(items) <= (2 if "_" in role else 1):
                break
            group[role] = sorted(items, key=lambda m: m["center"][0])
        if len(group) == len(ROLES):
            matches.append(group)
    return matches[0] if len(matches) == 1 else None


def references(folder):
    from PIL import Image

    result = {}
    for role in ROLES:
        with Image.open(folder / "references" / (role + ".png")) as source:
            result[role] = np.array(source.convert("RGBA"))
    return result


def render(mesh, folder, group, *, fixed=None, texture=None):
    from app.texturing import SurfaceRenderer
    from .silhouette import align

    if fixed is None:
        transforms = {}
        cameras = align(mesh, folder, 512, transforms=transforms)
    else:
        cameras, transforms = fixed
    if texture is None:
        texture = mesh.visual.material.baseColorTexture
    tex = np.asarray(texture.convert("RGB"))[::-1]
    renderer = SurfaceRenderer(mesh, uv_pass=True)
    try:
        for role in ROLES:
            matrix, ref = cameras[role]
            scale, offset = transforms[role]
            boxes = []
            for item in group[role]:
                x, y, w, h = item["box"]
                boxes.append(
                    [*(np.array([x, y]) * scale + offset), w * scale, h * scale]
                )
            coords = renderer.render(matrix, 512, positions=True)
            uv = coords[:, :, :2] * [tex.shape[1], tex.shape[0]] - 0.5
            rgb = cv2.remap(tex, uv.astype("f"), None, cv2.INTER_LINEAR)
            frame = np.dstack([rgb, ((coords[:, :, 3] > 0.5) * 255).astype("uint8")])
            yield role, ref, frame, np.asarray(boxes)
    finally:
        renderer.close()


def score(ref, frame, boxes):
    # Include nearby duplicate strokes. Missing mesh cannot hide a missed mark.
    region = np.zeros(ref.shape[:2], bool)
    for x, y, w, h in boxes:
        pad = max(w, h) * 0.6
        region[
            max(0, int(y - pad)) : int(np.ceil(y + h + pad)),
            max(0, int(x - pad)) : int(np.ceil(x + w + pad)),
        ] = True

    def ink(image):
        return (
            region
            & (image[:, :, 3] > 200)
            & (cv2.cvtColor(image, cv2.COLOR_RGBA2GRAY) < 74)
        )

    a, b = ink(ref), ink(frame)
    if not a.any():
        return None
    return dict(
        overlap=round(float((a & b).sum() / (a | b).sum()), 4),
        missing=int((a & ~b).sum()),
        extra=int((b & ~a).sum()),
    )


def panel(rows, rays=None):
    from PIL import Image, ImageDraw, ImageFont

    out = Image.new("RGB", (780, 954 if rays else 886), "#f6f8fb")
    draw = ImageDraw.Draw(out)
    try:
        font = ImageFont.truetype("arial.ttf", 23)
    except OSError:
        font = ImageFont.load_default(22)
    draw.rectangle((0, 0, 780, 55), fill="#183447")
    for x, title in [(295, "Referência"), (618, "Modelo 3D")]:
        draw.text((x, 28), title, anchor="mm", fill="white", font=font)
    labels = ["Frente", "Frente ¾ E", "Lateral E", "Lateral D", "Frente ¾ D"]
    for i, (role, ref, frame, boxes) in enumerate(rows):
        lo = boxes[:, :2].min(0)
        hi = (boxes[:, :2] + boxes[:, 2:]).max(0)
        center = (lo + hi) * 0.5
        width = int(max(70, 1.75 * (hi - lo)[0], 6 * boxes[:, 2:].max()))
        x, y = (center - [width / 2, width / 4]).round().astype(int)
        draw.text(
            (12, 138 + i * 166), labels[i], font=font, anchor="lm", fill="#183447"
        )
        for j, img in enumerate([ref, frame]):
            pic = (
                Image.fromarray(img)
                .crop((x, y, x + width, y + width // 2))
                .resize((316, 158), Image.Resampling.LANCZOS)
            )
            out.paste(pic, (137 + j * 323, 59 + i * 166), pic)
    if rays:
        labels = {
            "supported": "posição compatível",
            "inconsistent_views": "vistas divergentes",
            "surface_unconfirmed": "sem encaixe confirmado",
        }
        for i, item in enumerate(rays):
            side = ("Esquerda", "Direita")[i]
            draw.text(
                (14, 890 + i * 30),
                f"{side} na imagem frontal • {labels[item['state']]}",
                fill="#183447",
                font=font,
            )
    return out


def review(folder, output):
    from app.asset_attributes import load_paint_mesh
    from .eye_rays import inspect

    group = detect(references(folder))
    if not group:
        return None
    mesh = load_paint_mesh(folder / "model.glb")
    rows = list(render(mesh, folder, group))
    stats = {role: score(ref, frame, boxes) for role, ref, frame, boxes in rows}
    rays = inspect(mesh, folder, group)
    image = panel(rows, rays)
    temp = output.with_suffix(".tmp")
    image.save(temp, format="PNG")
    temp.replace(output)
    return dict(features=group, views=stats, rays=rays)
