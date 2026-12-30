"""Register four reference views on a fixed UV surface with round-trip checks."""

import numpy as np
import cv2
from PIL import Image
from app.texturing import SurfaceRenderer
from .silhouette import align

CARDINALS = ("front", "left", "back", "right")


def draw(texture, uv):
    h, w = texture.shape[:2]
    return cv2.remap(
        texture,
        uv[:, :, :2] * np.array([w, h], np.float32) - 0.5,
        None,
        cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_REPLICATE,
    )


def registration(rgb, valid, ref):
    def gray(img, mask):
        return np.where(mask, cv2.cvtColor(img, cv2.COLOR_RGB2GRAY), 127).astype(
            "uint8"
        )

    a = gray(rgb, valid)
    b = gray(ref[:, :, :3], ref[:, :, 3] > 200)

    def flow(x, y):
        return cv2.calcOpticalFlowFarneback(x, y, None, 0.5, 4, 21, 4, 7, 1.5, 0)

    forward, reverse = flow(a, b), flow(b, a)
    return checked(forward, reverse, valid, ref[:, :, 3] > 240)


def checked(forward, reverse, valid, opaque):
    grid = np.indices(valid.shape, dtype="f")[::-1].transpose(1, 2, 0)
    xy = grid + forward
    back = cv2.remap(reverse, xy, None, cv2.INTER_LINEAR)
    mask = cv2.erode(opaque.astype("uint8"), np.ones((7, 7), "uint8"))
    ok = cv2.erode(valid.astype("uint8"), np.ones((7, 7), "uint8")) > 0
    ok &= (mask > 0) & (cv2.remap(mask, xy, None, cv2.INTER_NEAREST) > 0)
    ok &= np.sum((forward + back) ** 2, axis=2) < 1.5**2
    ok &= np.sum(forward**2, axis=2) < 24**2
    dy, dx = np.gradient(forward, axis=(0, 1))
    # Reject folded, strongly stretched or compressed correspondences.
    det = (1 + dx[:, :, 0]) * (1 + dy[:, :, 1]) - dy[:, :, 0] * dx[:, :, 1]
    return xy, ok & (det > 0.55) & (det < 1.7)


def transfer(texture, views):
    h, w = texture.shape[:2]
    accum = np.zeros((h * w, 7), "f")
    votes = {}
    if set(views) != set(CARDINALS):
        raise ValueError("Expected four cardinal directions")
    for role in CARDINALS:
        uv, ref = views[role]
        rgb = draw(texture, uv)
        xy, ok = registration(rgb, uv[:, :, 3] > 0.5, ref)
        pixels = uv[ok, :2] * [w, h] - 0.5
        x, y = np.floor(pixels).astype(int).T
        u, v = (pixels - np.floor(pixels)).T
        current = rgb[ok].astype("f")
        direct = ref[ok, :3] - current
        corrected = cv2.remap(ref[:, :, :3], xy, None, cv2.INTER_LINEAR)[ok] - current
        values = np.column_stack((np.ones(len(current), "f"), direct, corrected))
        votes[role] = len(values)
        for xx, wx in [(x, 1 - u), (x + 1, u)]:
            for yy, wy in [(y, 1 - v), (y + 1, v)]:
                idx = yy.clip(0, h - 1) * w + xx.clip(0, w - 1)
                np.add.at(accum, idx, values * (wx * wy)[:, None])

    def blur(a, sigma):
        return np.stack(
            [cv2.GaussianBlur(c, (0, 0), sigma) for c in a.transpose(2, 0, 1)], axis=2
        )

    data = blur(accum.reshape(h, w, 7), 1.25)
    delta = data[:, :, 1:] / np.maximum(data[:, :, :1], 0.06)

    def paint(change):
        return (
            np.rint(texture + np.clip(change, -48, 48) * 0.65)
            .clip(0, 255)
            .astype("uint8")
        )

    return dict(
        direct=paint(delta[:, :, :3]),
        flow=paint(delta[:, :, 3:]),
        tone=paint(blur(delta[:, :, 3:], 3.0)),
    ), votes


def trial(mesh, folder, *, base_texture=None):
    cameras = align(mesh, folder, 512)
    renderer = SurfaceRenderer(mesh, uv_pass=True)
    try:
        pairs = {
            k: (renderer.render(m, 512, positions=True), ref)
            for k, (m, ref) in cameras.items()
        }
    finally:
        renderer.close()
    if base_texture is None:
        base_texture = mesh.visual.material.baseColorTexture
    base = np.asarray(base_texture.convert("RGB"))[::-1]
    modes, votes = transfer(base, {k: pairs[k] for k in CARDINALS})
    return (
        {k: Image.fromarray(a[::-1]) for k, a in dict(original=base, **modes).items()},
        votes,
        pairs,
    )


def gaps_only(original, filled, candidate, diagnostic):
    from app.local_paint import recorded_paint_masks
    from .paint import FALLBACK

    seen, missing, protected = recorded_paint_masks(diagnostic)
    a, b, c = [np.asarray(tex) for tex in (original, filled, candidate)]
    if a.shape != b.shape or b.shape != c.shape or a.shape != diagnostic.shape:
        raise ValueError("Mismatched paint evidence")
    eligible = missing & ~seen & ~protected & np.all(a == FALLBACK, axis=2)
    if np.any(b[~eligible] != a[~eligible]):
        raise ValueError("Unexpected change outside gaps")
    mask = eligible & np.any(a != b, axis=2)
    return Image.fromarray(np.where(mask[:, :, None], c, b))


DIAGONALS = ("front_left", "front_right", "back_left", "back_right")
MODES = ("original", "direct", "flow", "tone")


def errors_by_view(measurements, roles):
    data = np.asarray([[measurements[role][m] for role in roles] for m in MODES], float)
    if (
        data.shape != (4, len(roles), 2)
        or not np.isfinite(data).all()
        or np.any(data < 0)
    ):
        raise ValueError("Invalid view scores")
    return data


def choose(measurements):
    """Choose on four source views only. Do not retune after diagonal validation."""
    data = errors_by_view(measurements, CARDINALS)
    delta = data - data[0]
    gain = (delta / np.maximum(1e-6, data[0])).mean(axis=(1, 2))
    gain[np.any(delta > 0, axis=(1, 2))] = np.inf
    return MODES[int(np.argmin(gain))]


def verify(measurements):
    chosen = choose(measurements)
    data = errors_by_view(measurements, DIAGONALS)
    delta = data[MODES.index(chosen)] - data[0]
    return chosen if (delta <= 0).all() and (delta.mean(0) < 0).all() else "original"
