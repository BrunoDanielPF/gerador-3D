"""Bound unsupported channel differences without moving texture detail."""

import numpy as np
from PIL import Image
from app.coherent_control import ANGLES
from app.local_paint import recorded_paint_masks

PAIRS = ((0, 1), (0, 2), (1, 2))


def limits(refs):
    if set(refs) != set(ANGLES):
        raise ValueError("Eight references required")
    intervals = []
    for role in ANGLES:
        image = np.asarray(refs[role])
        if image.ndim != 3 or image.shape[2] != 4 or image.dtype != np.uint8:
            raise ValueError("Expected RGBA")
        rgb = image[image[:, :, 3] >= 240, :3].astype(np.int16)
        if len(rgb) < 100:
            raise ValueError("Insufficient opaque samples")
        intervals.append(
            [
                (int((rgb[:, i] - rgb[:, j]).min()), int((rgb[:, i] - rgb[:, j]).max()))
                for i, j in PAIRS
            ]
        )
    data = np.array(intervals)
    return np.stack([data[:, :, 0].min(0), data[:, :, 1].max(0)], axis=1)


def project(rgb, bounds):
    """Each step transfers equal integer amounts, keeping the RGB sum fixed."""
    result = rgb.astype(np.int16)
    for _ in range(5):
        changed = False
        for (i, j), (low, high) in zip(PAIRS, bounds, strict=True):
            delta = result[:, i] - result[:, j]
            shift = (
                np.maximum(delta - high, 0) // 2 - np.maximum(low - delta, 0) // 2
            ).astype(np.int16)
            shift = np.minimum(shift, np.minimum(result[:, i], 255 - result[:, j]))
            shift = np.maximum(shift, np.maximum(-result[:, j], result[:, i] - 255))
            if shift.any():
                changed = True
                result[:, i] -= shift
                result[:, j] += shift
        if not changed:
            break
    return result.astype(np.uint8)


def masks(folder, stem):
    def read(path, mode):
        with Image.open(path) as im:
            return np.asarray(im.convert(mode))

    def diagnostic(name):
        f = folder / "diagnostics" / (stem + "-" + name + ".png")
        return read(f, "RGB") if f.exists() else None

    return recorded_paint_masks(
        diagnostic("conflicts"),
        diagnostic("head-sources"),
        diagnostic("wheel-paint-sources"),
    )


def variants(folder, stem, original):
    def read(path, mode):
        with Image.open(path) as im:
            return np.asarray(im.convert(mode))

    refs = {k: read(folder / "references" / (k + ".png"), "RGBA") for k in ANGLES}
    bounds = limits(refs)
    seen, gap, protected = masks(folder, stem)
    raw = np.asarray(original.convert("RGB"))
    if raw.shape[:2] != seen.shape:
        raise ValueError("Atlas size mismatch")
    result = raw.copy()
    eligible = (seen | gap) & ~protected
    result[eligible] = project(raw[eligible], bounds)
    changed = np.any(result != raw, axis=2)

    def subset(mask):
        return Image.fromarray(np.where(mask[:, :, None], result, raw))

    return dict(
        original=original,
        observed=subset(seen),
        gaps=subset(gap),
        combined=Image.fromarray(result),
    ), dict(
        bounds=bounds.tolist(),
        observed=int((changed & seen).sum()),
        gaps=int((changed & gap).sum()),
        protected=int(protected.sum()),
    )


def local_bounds(pairs, shape):
    """Union of material colors near all projections with two independent views."""
    import cv2

    h, w = shape
    low = np.full((h * w, 3), 255, np.uint8)
    high = np.zeros_like(low)
    count = np.zeros(h * w, np.uint8)
    if set(pairs) != set(ANGLES):
        raise ValueError("Missing camera")
    for uv, ref in pairs.values():
        kernel = np.ones((17, 17), np.uint8)
        region = (uv[:, :, 3] > 0.5) & (ref[:, :, 3] > 240)
        pixels = uv[region, :2] * [w, h] - 0.5
        base = np.floor(pixels).astype(int)
        white = ref[:, :, :3].copy()
        white[ref[:, :, 3] <= 240] = 255
        black = ref[:, :, :3].copy()
        black[ref[:, :, 3] <= 240] = 0
        lo = cv2.erode(white, kernel)[region]
        hi = cv2.dilate(black, kernel)[region]
        vote = np.zeros(h * w, bool)
        for dx, dy in ((0, 0), (0, 1), (1, 0), (1, 1)):
            xy = base + [dx, dy]
            weight = (1 - abs(xy - pixels)).prod(1)
            x, y = xy.T
            ok = (weight > 0.08) & (x >= 0) & (x < w) & (y >= 0) & (y < h)
            ids = y[ok] * w + x[ok]
            np.minimum.at(low, ids, lo[ok])
            np.maximum.at(high, ids, hi[ok])
            vote[ids] = True
        count += vote
    return (
        low.reshape(h, w, 3)[::-1],
        high.reshape(h, w, 3)[::-1],
        count.reshape(h, w)[::-1],
    )


def regional(folder, stem, mesh, texture):
    from app.texturing import SurfaceRenderer
    from .silhouette import align
    from .detail_guard import detail_mask

    views = align(mesh, folder, 512)
    renderer = SurfaceRenderer(mesh, uv_pass=True)
    try:
        pairs = {
            k: (renderer.render(matrix, 512, positions=True), ref)
            for k, (matrix, ref) in views.items()
        }
    finally:
        renderer.close()
    before = np.asarray(texture)
    seen, gaps, protected = masks(folder, stem)
    lo, hi, count = local_bounds(pairs, seen.shape)
    ink = detail_mask(before, seen)
    eligible = (count >= 2) & ~protected & ~ink
    residual = before.clip(lo, hi).astype(np.int16) - before
    changed = eligible & (np.abs(residual).max(2) > 10)
    proposed = (before + residual.clip(-48, 48)).astype(np.uint8)

    def patch(use):
        return Image.fromarray(np.where((changed & use)[:, :, None], proposed, before))

    field = coherent(mesh, before, ~protected & ~ink, eligible, residual.clip(-48, 48))
    return dict(
        field=field, seen=patch(seen), missing=patch(gaps), both=patch(seen | gaps)
    ), dict(
        seen=int((changed & seen).sum()),
        gaps=int((changed & gaps).sum()),
        ink=int(ink.sum()),
    )


def smooth_faces(mesh, ids, colors, delta, allow, weight):
    """Fit a residual field across adjacent triangles of the same part and tone."""
    import trimesh
    from scipy.sparse import coo_matrix, diags
    from scipy.sparse.linalg import spsolve

    verts, indices = np.unique(mesh.vertices, axis=0, return_inverse=True)
    geom = trimesh.Trimesh(verts, indices.ravel()[mesh.faces], process=False)
    n = len(mesh.faces)
    parts = np.asarray(
        mesh.vertex_attributes.get("_PART_ID", np.zeros(len(mesh.vertices)))
    ).ravel()[mesh.faces]
    if (parts != parts[:, :1]).any():
        raise ValueError("Unassigned part boundary")

    def avg(values, mask):
        totals = np.zeros((n, 3))
        np.add.at(totals, ids[mask], values[mask])
        return totals / np.maximum(1, np.bincount(ids[mask], minlength=n))[:, None]

    count = np.bincount(ids, minlength=n)
    tone = avg(colors, allow)
    votes = np.bincount(ids[weight], minlength=n)
    shift = avg(delta, weight)
    a, b = geom.face_adjacency.T
    span = (geom.face_normals[a] * geom.face_normals[b]).sum(1)
    diff = np.linalg.norm(tone[a] - tone[b], axis=1)
    valid = (
        (parts[a, 0] == parts[b, 0])
        & (span > 0.65)
        & (diff < 48)
        & (count[a] > 0)
        & (count[b] > 0)
    )
    adjacency = coo_matrix(
        ((span[valid] ** 2) * np.exp(-((diff[valid] / 32) ** 2)), (a[valid], b[valid])),
        shape=(n, n),
    ).tocsr()
    adjacency = adjacency + adjacency.T
    fidelity = votes / np.maximum(1, count)
    matrix = (
        diags(np.asarray(adjacency.sum(axis=1)).ravel() + fidelity + 0.06) - adjacency
    )
    correction = spsolve(matrix.tocsr(), shift * fidelity[:, None])
    if not np.isfinite(correction).all():
        raise ValueError("Invalid surface estimate")
    return correction[ids]


def coherent(mesh, texture, allow, vote, change):
    from app.texturing import rasterize_uv
    from scipy.ndimage import distance_transform_edt

    pos, norm = rasterize_uv(
        mesh,
        mesh.faces,
        mesh.visual.uv,
        np.arange(len(mesh.vertices)),
        len(texture),
        record_faces=True,
    )
    surface = pos[::-1, :, 3] > 0.5
    ids = np.rint(norm[::-1, :, 3][surface] - 1).astype(int)
    delta = smooth_faces(
        mesh, ids, texture[surface], change[surface], allow[surface], vote[surface]
    )
    field = np.zeros_like(texture, dtype="f")
    field[surface] = delta
    field[~allow] = 0
    dist, near = distance_transform_edt(~surface, return_indices=True)
    # Atlas rows are reversed relative to the baker. Pad only unambiguous neighbors.
    pad = (~surface) & (dist <= 8) & allow
    y, x = near[:, pad]
    same = np.max(abs(texture[pad].astype(int) - texture[y, x]), axis=1) < 16
    field[pad] = field[y, x] * same[:, None]
    return Image.fromarray(np.rint(texture + field).clip(0, 255).astype(np.uint8))


def restore(raw, filled, protected):
    a, b = np.asarray(raw), np.asarray(filled)
    if a.shape != b.shape or a.shape[:2] != protected.shape or protected.dtype != bool:
        raise ValueError("Unaligned source mask")
    changed = protected & np.any(a != b, axis=2)
    return Image.fromarray(np.where(changed[:, :, None], a, b)), int(changed.sum())


def compare_sources(folder, stem, mesh, refs, images, scores):
    """Veto rollbacks which expose the original fallback or degrade another view."""
    from app.regional_projection import assess
    from .footprint import accepted, orthographic

    if not any(
        (folder / "diagnostics" / (stem + "-" + kind + "-sources.png")).exists()
        for kind in ("head", "wheel-paint")
    ):
        return None
    _, missing, protected = masks(folder, stem)
    candidate, n = restore(images["original"], images["anchored"], protected & missing)
    report = dict(overlap=n, eligible=False)
    if not n:
        return report
    entries = {key: images[key] for key in ("original", "anchored")}
    entries["filtered"] = candidate
    check = {key: scores[key] for key in ("original", "anchored")}
    check.update(assess(mesh, refs, {"filtered": candidate}, {}, {}))
    report["perspective"] = check["filtered"].tolist()
    if accepted(check):
        parallel = orthographic(mesh, folder, entries)
        report["orthographic"] = {k: v.tolist() for k, v in parallel.items()}
        if accepted(parallel):
            images["source_guard"] = candidate
            scores["source_guard"] = check["filtered"]
            report["eligible"] = True
    return report
