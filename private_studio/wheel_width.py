"""Estimate tire width from opposing contact silhouettes, then shorten inner overhang."""

from PIL import Image
import numpy as np
from .tire import NAMES, array, gl


def contact(mask):
    if mask.ndim != 2 or mask.dtype != bool or not mask.any():
        raise ValueError("Invalid contact mask")
    y, x = np.nonzero(mask)
    width = np.ptp(x) + 1
    if width < 80:
        raise ValueError("Small contact mask")
    widths = []
    for line in mask[max(0, y.max() - round(width * 0.055)) : y.max()]:
        starts, ends = np.where(np.diff(np.r_[0, line, 0]) != 0)[0].reshape(-1, 2).T
        if len(starts) < 2:
            continue
        a, b = (ends - starts)[[0, -1]] / width
        if (
            0.04 <= min(a, b)
            and max(a, b) <= 0.19
            and abs(a - b) < 0.03
            and ends[0] < x.min() + 0.35 * width
            and starts[-1] > x.min() + 0.65 * width
        ):
            widths.append((a + b) / 2)
    if len(widths) < 3:
        raise ValueError("Insufficient contact")
    return float(np.median(widths))


def estimates(job):
    values = []
    for side in ["front", "back"]:
        with Image.open(job / "references" / (side + ".png")) as image:
            values.append(contact(np.asarray(image.convert("RGBA"))[:, :, 3] > 180))
    if np.ptp(values) > 0.025:
        raise ValueError("Opposing views disagree")
    return values


def compress(points, width):
    if not np.isfinite(width) or width <= 0 or not np.isfinite(points).all():
        raise ValueError("Invalid extent")
    sign = np.sign(points[0, 0])
    x = points[:, 0] * sign
    if x.min() <= 0:
        raise ValueError("Wheel crosses center")
    # Keep the outer half of the observed thickness, including rim relief.
    edge = x.max() - 0.5 * width
    if np.ptp(x) <= width:
        return points.copy()
    factor = 0.5 * width / (edge - x.min())
    if factor < 0.15:
        raise ValueError("Excessive compression")
    result = points.copy()
    result[:, 0] = sign * np.where(x < edge, edge + (x - edge) * factor, x)
    return result


def narrow(source, target, width):
    if source.resolve() == target.resolve():
        raise ValueError("Expected a copy")
    doc = gl.GLTF2.load(str(source))
    raw = bytearray(doc.binary_blob())
    stats = {}
    for node in doc.nodes:
        if node.name not in NAMES:
            continue
        (prim,) = doc.meshes[node.mesh].primitives
        a = prim.attributes
        if a.NORMAL is not None or a.TANGENT is not None or prim.targets:
            raise ValueError("Unsupported attributes")
        xyz = array(doc, raw, a.POSITION, "<f4", 3)
        old = float(np.ptp(xyz[:, 0]))
        xyz[:] = compress(xyz, width)
        acc = doc.accessors[a.POSITION]
        acc.min, acc.max = xyz.min(0).tolist(), xyz.max(0).tolist()
        stats[node.name] = [old, float(np.ptp(xyz[:, 0]))]
    if set(stats) != NAMES:
        raise ValueError("Missing wheels")
    doc.set_binary_blob(bytes(raw))
    doc.save_binary(str(target))
    return stats
