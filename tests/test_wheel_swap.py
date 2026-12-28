import numpy as np
import pytest
import trimesh
from app.wheel_swap import wheel, layout, trim, textured_solid, radial_colors
from app.wheel_motion import save, reopen
from PIL import Image
import pygltflib as gl


def components():
    return [
        wheel(0.25, 0.1, np.full((32, 3), 66), 0.015).apply_translation(c)
        for c in [[0, 0.25, 0.7], [-0.55, 0.25, -0.7], [0.55, 0.25, -0.7]]
    ]


def box():
    b = trimesh.creation.box()
    b.visual = trimesh.visual.TextureVisuals(
        uv=b.vertices[:, :2] + 0.5,
        material=trimesh.visual.material.PBRMaterial(
            baseColorTexture=Image.new("RGB", (16, 16), "blue")
        ),
    )
    return b


def test_layout_requires_two_axles():
    a, b, c = components()
    assert layout([c, b, a]) == [a, b, c]
    for invalid in ([a, b], [b, c, c], [a, b, b], [a, b, c, a]):
        with pytest.raises(ValueError):
            layout(invalid)


def test_shell_cuts_are_closed():
    b = box()
    part = trim(
        b, textured_solid(b), np.array([0, 0, 0.4]), np.array([0, 0, -0.4]), [0.05, 0.1]
    )
    assert textured_solid(part).volume() == pytest.approx(0.425)
    assert np.isfinite(part.visual.uv).all()


def test_no_side_view_rejects_paint():
    with pytest.raises(ValueError):
        radial_colors({}, {})


def test_wheel_animation_roundtrip(tmp_path):
    frame = trimesh.creation.box()
    frame.visual.vertex_colors = [40, 50, 60, 255]
    file = tmp_path / "asset.glb"
    moving = components()
    save(file, box(), [frame], moving)
    _, _, parts = reopen(file)
    for old, new in zip(moving, parts):
        np.testing.assert_allclose(new.bounds, old.bounds, atol=1e-6)
        assert new.is_volume
    doc = gl.GLTF2.load(str(file))
    assert len(doc.animations[0].channels) == 3
    assert all(c.target.path == "rotation" for c in doc.animations[0].channels)
