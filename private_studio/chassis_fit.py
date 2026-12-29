"""Fit the track width and upper body while preserving rolling circles."""

from PIL import Image
import numpy as np
from scipy.optimize import least_squares
from .tire import gl, array, NAMES

ROLES = (
    "front",
    "front_left",
    "left",
    "back_left",
    "back",
    "back_right",
    "right",
    "front_right",
)


def ratios(folder):
    result = []
    for role in ROLES:
        with Image.open(folder / "references" / (role + ".png")) as im:
            y, x = np.nonzero(np.asarray(im.convert("RGBA"))[:, :, 3] > 127)
        if not len(y) or min(np.ptp(x), np.ptp(y)) < 32:
            raise ValueError("Empty view")
        result.append(np.ptp(x) / np.ptp(y))
    return np.asarray(result)


def transform(points, scale, roof):
    if np.shape(scale) != (2,) or not (
        0.78 <= scale[0] <= 1.18
        and 0.72 <= scale[1] <= 1.25
        and np.isfinite(roof)
        and roof > 0
    ):
        raise ValueError("Invalid scaling")
    result = np.array(points, dtype=float, copy=True)
    result[..., 0] *= scale[0]
    result[..., 1] += np.maximum(0, result[..., 1] - roof) * (scale[1] - 1)
    return result


def project(points):
    out = []
    for theta in np.arange(8) * np.pi / 4:
        c, s = np.cos(theta), np.sin(theta)
        horizontal = points[:, 0] * c - points[:, 2] * s
        vertical = (
            points[:, 1] - 0.14 * (points[:, 0] * s + points[:, 2] * c)
        ) / np.hypot(1, 0.14)
        out.append(np.ptp(horizontal) / np.ptp(vertical))
    return np.array(out)


def fit(points, target, roof):
    if (
        np.shape(target) != (8,)
        or not np.isfinite(target).all()
        or np.min(target) <= 0
        or not 0 < roof < points[:, 1].max()
    ):
        raise ValueError("Invalid views")

    def residual(q):
        return np.log(project(transform(points, q, roof)) / target)

    scaled = least_squares(
        lambda q: np.r_[residual(q), 0.32 * (q - 1)],
        np.ones(2),
        bounds=([0.78, 0.72], [1.18, 1.25]),
        loss="soft_l1",
        f_scale=0.055,
    )
    return dict(
        scale=scaled.x.tolist(),
        roof=float(roof),
        initial=residual([1, 1]).tolist(),
        final=residual(scaled.x).tolist(),
    )


def export(source, dest, plan=None, folder=None):
    if source.resolve() == dest.resolve():
        raise ValueError("Need a copy")
    doc = gl.GLTF2.load(str(source))
    raw = bytearray(doc.binary_blob())
    (skin,) = doc.skins
    bones = [doc.nodes[i] for i in skin.joints]
    if (
        bones[0].name != "BoneBody"
        or set(bones[0].children) != set(skin.joints[1:])
        or any(b.rotation or b.scale or b.matrix for b in bones)
    ):
        raise ValueError("Unknown rig")
    pivots = {n.name[4:]: np.array(n.translation) for n in bones}
    if not NAMES <= pivots.keys() or np.any(pivots["Body"]):
        raise ValueError("Invalid axes")
    data = {}
    for node in doc.nodes:
        if node.mesh is None:
            continue
        (prim,) = doc.meshes[node.mesh].primitives
        a = prim.attributes
        if (
            a.NORMAL is not None
            or a.TANGENT is not None
            or prim.targets
            or node.skin != 0
            or doc.accessors[a.POSITION].componentType != gl.FLOAT
        ):
            raise ValueError("Unsupported mesh")
        data[node.name] = (
            doc.accessors[a.POSITION],
            array(doc, raw, a.POSITION, "<f4", 3),
        )
    if set(data) != NAMES | {"Body"}:
        raise ValueError("Unexpected parts")
    vertices = np.vstack([v for _, v in data.values()])
    if plan is None:
        roof = max(float(data[k][1][:, 1].max()) for k in NAMES) + 0.005 * np.ptp(
            vertices[:, 1]
        )
        plan = fit(vertices, ratios(folder), roof)
    scale, roof = plan["scale"], plan["roof"]
    if any(data[k][1][:, 1].max() > roof for k in NAMES):
        raise ValueError("Wheel beyond envelope")
    for name, (acc, v) in data.items():
        old = v.copy()
        v[:] = transform(old, scale, roof)
        if name in NAMES and not np.array_equal(old[:, 1:], v[:, 1:]):
            raise ValueError("Wheel deformed")
        acc.min = v.min(0).tolist()
        acc.max = v.max(0).tolist()
    bind = array(doc, raw, skin.inverseBindMatrices, "<f4", 16).reshape(-1, 4, 4)
    for i, b in enumerate(bones):
        expected = np.eye(4)
        expected[3, :3] = -np.array(b.translation)
        if not np.allclose(bind[i], expected):
            raise ValueError("Unsupported bind")
        b.translation = transform(b.translation, scale, roof).tolist()
        bind[i, 3, :3] = -np.array(b.translation)
    doc.set_binary_blob(bytes(raw))
    doc.save_binary(str(dest))
    return plan
