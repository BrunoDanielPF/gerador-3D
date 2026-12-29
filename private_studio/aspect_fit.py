"""Study scale ambiguity in independently cropped orthographic views."""

import numpy as np
from scipy.optimize import least_squares
from .chassis_fit import project


def axes(points, ratios):
    points = np.asarray(points, dtype=float)
    ratios = np.asarray(ratios, dtype=float)
    if (
        points.ndim != 2
        or points.shape[1] != 3
        or len(points) < 4
        or not np.isfinite(points).all()
        or (np.ptp(points, 0) <= 1e-7).any()
        or ratios.shape != (8,)
        or not np.isfinite(ratios).all()
        or (ratios <= 0).any()
    ):
        raise ValueError("Invalid dimensions or views")

    def error(x):
        return np.log(project(points * np.exp([x[0], x[1], 0])) / ratios)

    fit = least_squares(
        error, [0.0, 0.0], bounds=(-0.4, 0.4), loss="soft_l1", f_scale=0.04, max_nfev=50
    )
    if not fit.success:
        raise ValueError("Aspect fit failed")
    scale = np.exp([*fit.x, 0])
    scale *= np.ptp(points, 0).max() / np.ptp(points * scale, 0).max()
    return scale


def static_copy(src, dest, job, *, scale=None, chassis=None):
    from .chassis_fit import ratios, transform
    from .tire import gl, array
    from .paint_package import image_and_buffer
    from app.asset_attributes import load_paint_mesh

    if src.resolve() == dest.resolve() or (chassis is not None and scale is not None):
        raise ValueError("Invalid target or conflicting plans")
    mesh = load_paint_mesh(src)
    if chassis is None:
        scale = (
            axes(mesh.vertices, ratios(job))
            if scale is None
            else np.asarray(scale, float)
        )
        if scale.shape != (3,) or not np.isfinite(scale).all() or (scale <= 0).any():
            raise ValueError("Invalid scale")
    else:
        width, height = chassis["scale"]
        roof = chassis["roof"]
        scale = np.array([width, height, 1.0])
    doc = gl.GLTF2.load(str(src))
    (obj,) = doc.meshes
    (prim,) = obj.primitives
    attr = prim.attributes
    if doc.skins or doc.animations or attr.TANGENT is not None:
        raise ValueError("Static without tangents required")
    raw = bytearray(doc.binary_blob())
    xyz = array(doc, raw, attr.POSITION, "<f4", 3)
    if not np.array_equal(xyz, mesh.vertices):
        raise ValueError("Unexpected transform")
    center = mesh.bounds.mean(0)
    center[1] = mesh.bounds[0, 1]
    if chassis is None:
        xyz[:] = (mesh.vertices - center) * scale + center
    else:
        xyz[:] = transform(mesh.vertices, chassis["scale"], roof)
    acc = doc.accessors[attr.POSITION]
    acc.min, acc.max = xyz.min(0).tolist(), xyz.max(0).tolist()
    normals = array(doc, raw, attr.NORMAL, "<f4", 3)
    if chassis is None:
        normals[:] /= scale
    else:
        normals[:, 0] /= width
        normals[mesh.vertices[:, 1] > roof, 1] /= height
    normals[:] /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-8)
    doc.set_binary_blob(bytes(raw))
    doc.save_binary(str(dest))
    check = load_paint_mesh(dest)
    if not (
        np.array_equal(check.vertices, xyz)
        and np.array_equal(check.faces, mesh.faces)
        and np.array_equal(check.visual.uv, mesh.visual.uv)
        and np.array_equal(image_and_buffer(src)[0], image_and_buffer(dest)[0])
    ):
        raise ValueError("Invalid GLB")
    return scale.tolist()
