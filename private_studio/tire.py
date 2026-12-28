"""Measure radial runout around the actual bind pivot. Preserve the axle and UVs."""

from pathlib import Path
import numpy as np
import json
import pygltflib as gl
from scipy.ndimage import gaussian_filter1d

NAMES = {
    f"Wheel{axle}{side}" for axle in ("Front", "Rear") for side in ("Left", "Right")
}


def support(yz, count=720):
    angles = np.arange(count) * 2 * np.pi / count
    return (yz @ np.stack((np.cos(angles), np.sin(angles)))).max(axis=0)


def profile(xyz, pivot):
    yz = xyz[:, 1:] - pivot[1:]
    envelope = support(yz)
    radius = np.linalg.norm(yz, axis=1).max()
    if not np.isfinite(radius) or radius <= 0 or envelope.min() <= 0:
        raise ValueError("Invalid wheel pivot")
    return dict(
        radius=float(radius),
        runout=float(np.ptp(envelope)),
        gap=float(pivot[1] - envelope.min()),
        tilt=float(np.ptp(support_oblique(xyz, pivot))),
    )


def support_oblique(xyz, pivot):
    points = xyz - pivot
    angle = np.arange(360) * np.pi / 180
    return (
        points[:, 1:] @ np.stack((np.cos(angle), np.sin(angle)))
        + np.sign(pivot[0]) * points[:, 0:1] * 0.5
    ).max(axis=0)


def volume(triangles):
    return (
        np.einsum(
            "ij,ij->", triangles[:, 0], np.cross(triangles[:, 1], triangles[:, 2])
        )
        / 6
    )


def adjust(xyz, pivot, faces, *, balance=True):
    before = profile(xyz, pivot)
    radius = before["radius"]
    report = dict(before=before, after=before, amount=0.0)
    if not 0.002 < before["runout"] / radius < 0.12:
        return xyz, report
    yz = xyz[:, 1:] - pivot[1:]
    rad = np.linalg.norm(yz, axis=1)
    angle = np.arctan2(yz[:, 1], yz[:, 0]) % (2 * np.pi)
    deficit = gaussian_filter1d(radius - support(yz), 6, mode="wrap")
    lift = np.interp(angle * 720 / (2 * np.pi), np.arange(720), deficit, period=720)
    # Move only the outer band, never past the original circular cutter.
    blend = np.clip((rad / radius - 0.68) / 0.27, 0, 1)
    delta = np.minimum.reduce(
        [np.maximum(radius - rad, 0), lift * blend, np.full_like(rad, radius * 0.045)]
    )
    old = xyz[faces].astype(float)

    def normals(t):
        return np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])

    original = normals(old)
    norm = np.linalg.norm(original, axis=1)
    valid = norm > radius**2 * 1e-10
    for amount in (1.0, 0.5, 0.25, 0.125):
        candidate = xyz.copy()
        candidate[:, 1:] += yz * (amount * delta / np.maximum(rad, 1e-8))[:, None]
        if balance:
            start = volume(old - pivot)
            end = volume(candidate[faces].astype(float) - pivot)
            if start <= 0 or end < start:
                continue
            candidate[:, 1:] = pivot[1:] + (candidate[:, 1:] - pivot[1:]) * np.sqrt(
                start / end
            )
            if abs(volume(candidate[faces].astype(float) - pivot) / start - 1) > 1e-6:
                continue
        updated = normals(candidate[faces].astype(float))
        size = np.linalg.norm(updated, axis=1)
        if np.any(
            valid
            & (
                (size < 0.5 * norm)
                | (size > 1.6 * norm)
                | ((updated * original).sum(1) < 0.85 * size * norm)
            )
        ):
            continue
        after = profile(candidate, pivot)
        if (
            after["runout"] < 0.98 * before["runout"]
            and after["tilt"] <= before["tilt"] + 1e-7
            and after["gap"] <= before["gap"] + 1e-7
            and after["radius"] <= radius + 1e-7
        ):
            report.update(amount=amount, after=after)
            return candidate, report
    return xyz, report


def array(doc, blob, index, dtype, width):
    acc = doc.accessors[index]
    view = doc.bufferViews[acc.bufferView]
    if view.byteStride or acc.sparse:
        raise ValueError("Expected packed data")
    return np.frombuffer(
        blob,
        dtype=dtype,
        count=acc.count * width,
        offset=(view.byteOffset or 0) + (acc.byteOffset or 0),
    ).reshape(-1, width)


def repair(source, dest, *, balance=True):
    if Path(source).resolve() == Path(dest).resolve():
        raise ValueError("Use a copy")
    doc = gl.GLTF2.load(str(source))
    raw = bytearray(doc.binary_blob())
    nodes = {n.name: n for n in doc.nodes}
    if not NAMES <= nodes.keys():
        raise ValueError("Missing wheels")
    report = {}
    for name in sorted(NAMES):
        node = nodes[name]
        pivot = np.asarray(nodes["Bone" + name].translation, float)
        prim = doc.meshes[node.mesh].primitives[0]
        acc = doc.accessors[prim.attributes.POSITION]
        if (
            acc.componentType != gl.FLOAT
            or acc.type != "VEC3"
            or prim.attributes.NORMAL is not None
        ):
            raise ValueError("Unexpected position or normal format")
        coords = array(doc, raw, prim.attributes.POSITION, "<f4", 3)
        dtype = {gl.UNSIGNED_SHORT: "<u2", gl.UNSIGNED_INT: "<u4"}[
            doc.accessors[prim.indices].componentType
        ]
        faces = array(doc, raw, prim.indices, dtype, 1).reshape(-1, 3)
        revised, report[name] = adjust(coords, pivot, faces, balance=balance)
        if report[name]["amount"]:
            coords[:] = revised
            acc.min = coords.min(0).tolist()
            acc.max = coords.max(0).tolist()
    doc.set_binary_blob(bytes(raw))
    doc.save_binary(str(dest))
    return report


def audit(source, candidate, static, report):
    """Reopen both clips. Only wheel positions may differ in the binary payload."""
    import trimesh
    from app.rigid_parts import solid, assembled, inspect_rest

    old = gl.GLTF2.load(str(source))
    doc = gl.GLTF2.load(str(candidate))
    data = bytearray(doc.binary_blob())
    original, modified = json.loads(old.to_json()), json.loads(doc.to_json())
    for node in doc.nodes:
        if node.name in NAMES:
            index = doc.meshes[node.mesh].primitives[0].attributes.POSITION
            for bound in ("min", "max"):
                original["accessors"][index].pop(bound, None)
                modified["accessors"][index].pop(bound, None)
    if original != modified:
        raise ValueError("Changed rig")
    nodes = {n.name: n for n in doc.nodes}
    for name in NAMES:
        attr = doc.meshes[nodes[name].mesh].primitives[0].attributes
        a = array(doc, data, attr.POSITION, "<f4", 3)
        b = array(old, old.binary_blob(), attr.POSITION, "<f4", 3)
        if not np.array_equal(a[:, 0], b[:, 0]):
            raise ValueError("Axle drift")
        a[:] = b
    if data != old.binary_blob():
        raise ValueError("Other GLB data changed")
    scene = trimesh.load(candidate, force="scene", process=False)
    base = trimesh.load(static, force="mesh", process=False)
    views = inspect_rest(base, assembled(scene, {}, 0))
    parts = {
        name: solid(scene.geometry[scene.graph[name][1]])
        for name in scene.graph.nodes_geometry
    }
    volume_error = float(abs(sum(p.volume() for p in parts.values()) / base.volume - 1))
    collisions = {}
    for name in sorted(NAMES):
        wheel = parts[name]
        pivot = np.array(nodes["Bone" + name].translation)
        centered = wheel.translate(-pivot)
        collisions[name] = [
            float(
                abs(
                    (
                        centered.rotate([angle, 0, 0]).translate(pivot) ^ parts["Body"]
                    ).volume()
                )
                / wheel.volume()
            )
            for angle in range(0, 360, 15)
        ]
    passed = (
        volume_error <= 1e-5
        and all(v["iou"] >= 0.999 and v["mae"] <= 0.005 for v in views.values())
        and max(max(row) for row in collisions.values()) <= 0.001
    )
    return dict(
        accepted=passed,
        wheels=report,
        views=views,
        relative_volume_error=volume_error,
        overlap=collisions,
    )
