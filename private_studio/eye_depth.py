"""Fit depth from opposite profile landmarks along the frontal camera ray."""

import numpy as np
from .eye_band import detect, spots, project
from app.texturing import SurfaceRenderer


def fit(mesh, cameras, region):
    match = detect(mesh, cameras, region)
    if not match:
        return None
    centers, size = match
    matrix = cameras["front"][2]
    renderer = SurfaceRenderer(mesh)
    try:
        visible = renderer.render(matrix, 512, positions=True)
    finally:
        renderer.close()
    x, y = centers.round().astype(int).T
    anchors = visible[y, x, :3]
    ray = -matrix[2, :3] / np.linalg.norm(matrix[2, :3])
    offsets = []
    slopes = [0.0, 0.0]
    shifts = [0.0, 0.0]
    for role, idx in [("left", 1), ("right", 0)]:
        image, _, view = cameras[role]
        pixel = project(anchors, view)[idx]
        choices = [
            (c, w)
            for c, w, h in spots(np.asarray(image))
            if 0.65 * size <= h <= 1.35 * size
            and abs(c[1] - pixel[1]) <= 0.55 * size
            and abs(c[0] - pixel[0]) <= 1.6 * size
        ]
        if len(choices) != 1:
            return None
        offsets.append(
            float((choices[0][0][0] - pixel[0]) / (256 * (view[0, :3] @ ray)))
        )
        # Estimate existing tangent on a narrow, visible strip through the eye.
        r = max(2, round(0.3 * size))
        if x[idx] < r or x[idx] + r >= 512:
            return None
        strip = visible[y[idx], x[idx] - r : x[idx] + r + 1]
        if not np.all(strip[:, 3] > 0.5):
            return None
        samples = project(strip[:, :3], view)[:, 0]
        extent = np.ptp(samples)
        existing = extent / (2 * r)
        gain = choices[0][1] / (0.8 * size)
        slopes[idx] = float(np.clip(gain - existing, 0, 0.76))
        # The nearest diagonal can veto motion in an incompatible direction.
        image45, _, diagonal = cameras["front_" + role]
        xy = project(anchors, diagonal)[idx]
        candidates = [
            c
            for c, w, h in spots(np.asarray(image45))
            if 0.65 * size < h < 1.35 * size and np.linalg.norm(c - xy) < 1.35 * size
        ]
        shift = offsets[-1]
        if len(candidates) == 1:
            other = (candidates[0][0] - xy[0]) / (256 * (diagonal[0, :3] @ ray))
            shift = (shift + other) / 2 if shift * other > 0 else 0.0
        shifts[idx] = float(shift)
    scale = size / (256 * np.linalg.norm(matrix[0, :3]))
    if abs(offsets[0] - offsets[1]) > 0.6 * scale or offsets[0] * offsets[1] <= 0:
        return None
    return dict(
        anchors=anchors.tolist(),
        ray=ray.tolist(),
        size=float(scale),
        offsets=offsets,
        slopes=slopes,
        shifts=shifts,
    )


def transform(points, plan, curve):
    anchors = np.asarray(plan["anchors"])
    ray = np.asarray(plan["ray"])
    size = plan["size"]
    if (
        not size > 0
        or not np.isclose(np.linalg.norm(ray), 1)
        or not np.isfinite(points).all()
    ):
        raise ValueError("Bad eye frame")
    offset = np.clip(np.mean(plan["offsets"]) / size, -0.85, 0.85)

    def field(vertices):
        # Smooth support with identical displacements for coincident UV vertices.
        delta = (vertices[:, None, :] - anchors) / size
        depth = delta @ ray
        vertical = delta[:, :, 1] * ray[2] - delta[:, :, 2] * ray[1]
        lateral = delta[:, :, 0]
        if curve in ("bridge", "taper", "rim"):
            # Fade continuously before the lower central facial region. Keep
            # the deformation along the frontal ray to preserve its outline.
            x = lateral.mean(1)
            y = vertical.mean(1)
            z = depth.mean(1)

            def ease(u):
                u = np.clip(u, 0, 1)
                return u * u * (3 - 2 * u)

            central = ease((np.abs(x) - 0.36) / 0.58)
            upper = ease((y + 0.20) / 0.80)
            mask = central + (1 - central) * upper
            if curve == "bridge":
                mask = ease((y + 0.20) / 1.0)
            if curve == "rim":
                # Bound displacement to the orbital band, excluding its
                # midline, lower cheeks, far sides and the rear of the head.
                mask = ease((np.abs(x) - 0.41) / 0.62) * ease((1.8 - np.abs(x)) / 0.75)
                mask *= (
                    ease((y + 0.54) / 0.71)
                    * ease((1.04 - y) / 0.92)
                    * ease((1.42 - np.abs(z)) / 1.22)
                )
                gain = plan.get("rim_gain", 1.0)
                if not 0 < gain <= 1:
                    raise ValueError("Unsafe orbital gain")
                return size * offset * 0.34 * gain * mask
            weight = np.exp(-((x / 1.65) ** 4 + (y / 1.22) ** 2 + (z / 1.3) ** 2))
            return size * offset * weight * mask
        if curve == "joined":
            # Smooth the pair together to avoid separate depressions under the brows.
            distance = (
                (lateral.mean(1) / 1.95) ** 4
                + (vertical.mean(1) / 1.5) ** 2
                + (depth.mean(1) / 1.6) ** 2
            )
            return size * offset * np.exp(-distance)
        if curve == "regional":
            distance = (
                (lateral / 0.92) ** 2 + (vertical / 0.92) ** 2 + (depth / 1.55) ** 2
            )
            return size * offset * (1 - np.prod(1 - np.exp(-distance), axis=1))
        if curve:
            slope = lateral * np.array([1.0, -1.0])
            distance = (
                (lateral / 1.65) ** 2 + (vertical / 1.9) ** 2 + (depth / 2.9) ** 2
            )
            if curve == "adaptive":
                change = np.clip(np.array(plan["shifts"]) / size, -0.85, 0.85)
                return size * (
                    (change * 0.8 + np.asarray(plan["slopes"]) * slope)
                    * np.exp(-distance)
                ).sum(1)
            return size * ((offset * 0.75 + 0.44 * slope) * np.exp(-distance)).sum(1)
        distance = (lateral / 2.5) ** 2 + (vertical / 2.6) ** 2 + (depth / 3.0) ** 2
        return size * offset * (1 - np.prod(1 - np.exp(-distance), axis=1))

    eps = size * 1e-4
    gradient = np.stack(
        [
            (field(points + axis) - field(points - axis)) / (2 * eps)
            for axis in np.eye(3) * eps
        ],
        1,
    )
    if (gradient @ ray < -0.75).any():
        raise ValueError("Unsafe depth change")
    revised = points + field(points)[:, None] * ray
    return revised, gradient


def export(src, dest, plan, curve, *, transport_tangents=False):
    from .tire import gl, array
    from .paint_package import image_and_buffer
    from app.asset_attributes import load_paint_mesh

    if src.resolve() == dest.resolve():
        raise ValueError("Original protected")
    mesh = load_paint_mesh(src)
    doc = gl.GLTF2.load(str(src))
    (obj,) = doc.meshes
    (prim,) = obj.primitives
    attr = prim.attributes
    if (
        doc.skins
        or doc.animations
        or (attr.TANGENT is not None and not transport_tangents)
    ):
        raise ValueError("Static geometry required")
    raw = bytearray(doc.binary_blob())
    xyz = array(doc, raw, attr.POSITION, "<f4", 3)
    if not np.array_equal(xyz, mesh.vertices):
        raise ValueError("Unexpected transform")
    revised, gradient = transform(mesh.vertices, plan, curve)
    xyz[:] = revised
    tri = xyz[mesh.faces].astype(float)
    normal = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    if (np.sum(normal * mesh.face_normals, axis=1) <= 0).any():
        raise ValueError("Face reversal")
    acc = doc.accessors[attr.POSITION]
    acc.min, acc.max = xyz.min(0).tolist(), xyz.max(0).tolist()
    normals = array(doc, raw, attr.NORMAL, "<f4", 3)
    ray = np.asarray(plan["ray"])
    normals[:] -= gradient * ((normals @ ray) / (1 + gradient @ ray))[:, None]
    normals[:] /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-8)
    if attr.TANGENT is not None:
        # Apply the forward Jacobian to tangents and retain handedness.
        tangent = array(doc, raw, attr.TANGENT, "<f4", 4)
        direction = tangent[:, :3]
        direction[:] += np.sum(direction * gradient, axis=1, keepdims=True) * ray
        direction[:] -= np.sum(direction * normals, axis=1, keepdims=True) * normals
        length = np.linalg.norm(direction, axis=1, keepdims=True)
        if not np.isfinite(length).all() or np.any(length < 1e-6):
            raise ValueError("Invalid tangent frame")
        direction[:] /= length
    doc.set_binary_blob(bytes(raw))
    doc.save_binary(str(dest))
    check = load_paint_mesh(dest)
    if not (
        np.array_equal(check.vertices, xyz)
        and np.array_equal(check.faces, mesh.faces)
        and np.array_equal(check.visual.uv, mesh.visual.uv)
        and np.array_equal(image_and_buffer(src)[0], image_and_buffer(dest)[0])
    ):
        raise ValueError("Invalid eye adjustment")
