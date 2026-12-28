import numpy as np
import pytest
import trimesh
from app.cargo_fit import palette, build, vertices, boxes
from app.paired_axles import fit_pairs
from app.portrait_motion import articulate
import pygltflib as gl


def test_missing_material_and_axle_support():
    image = np.zeros((120, 120, 4), np.uint8)
    image[:, :, 3] = 255
    with pytest.raises(ValueError):
        palette({"front": image})
    with pytest.raises(ValueError):
        fit_pairs({}, {}, None, None)


def test_cargo_solids_and_bounds():
    q = np.array([0, 1.2, -1, -0.25, 0.9, 0.52, 0, 0.74, 0, 1.15, 0.38, 0.8, 0.16])
    colors = {name: [40, 80, 120] for name, _, _ in boxes(q)}
    parts = build(q, colors)
    assert all(part.is_volume for part in parts)
    points = vertices(q).reshape(-1, 8, 3)
    for obj, v in zip(parts[:-1], points[:-1], strict=True):
        np.testing.assert_allclose(obj.bounds, [v.min(0), v.max(0)])


def test_pose_keeps_vertices_and_preserves_existing_clip(tmp_path):
    scene = trimesh.Scene()
    for i, label in enumerate(
        ["head", "body", "ear1", "ear-1", "eye1", "eye-1", "muzzle", "nose"]
    ):
        obj = trimesh.creation.box().apply_translation([(-1) ** i, i, 0])
        scene.add_geometry(obj, node_name=label, geom_name=label)
    src = tmp_path / "model.glb"
    dst = tmp_path / "pose.glb"
    scene.export(src)
    assert articulate(src, dst)
    doc = gl.GLTF2.load(str(dst))
    assert doc.animations[0].name == "Look"
    assert len(doc.animations[0].channels) == 3
    assert not articulate(dst, src)
    assert not gl.GLTF2.load(str(src)).animations
