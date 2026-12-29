import manifold3d as mf
import numpy as np
import pytest
import trimesh
from private_studio.wheel_well import carve, envelope


def body():
    box = trimesh.creation.box(extents=[1, 1, 1])
    data = np.zeros((8, 13), dtype="f")
    data[:, :3] = box.vertices
    data[:, 9] = 1
    return data, box.faces


def test_cut_wheel_space_keeps_closed_body_and_rigid_seams():
    data, faces = body()
    tool = mf.Manifold.cube([0.2, 0.2, 0.2], True).translate([0.45, 0, 0])
    pts, tri, stats = carve(data, faces, [tool], [0.3, 0.7])
    assert stats["volume_loss"] == pytest.approx(0.006)
    assert stats["caps"] > 0 and stats["overlap"] == pytest.approx(0)
    assert np.all(pts[:, 9] == 1)
    assert (pts[:, 3] == np.float32(0.3)).any()
    result = trimesh.Trimesh(pts[:, :3], tri)
    assert result.is_volume and result.volume == pytest.approx(0.994)


def test_never_split_or_remove_large_body():
    data, faces = body()
    with pytest.raises(ValueError, match="connectivity"):
        carve(data, faces, [mf.Manifold.cube([0.01, 2, 2], True)], [0, 0])
    data[0, 5] = 1
    with pytest.raises(ValueError, match="rigid"):
        carve(data, faces, [], [0, 0])


@pytest.mark.parametrize("side", [-1, 1])
def test_motion_envelope_covers_full_turn_and_optional_bottom(side):
    pivot = np.array([side * 0.35, 0.12, 0.5])
    points = np.array([[side * 0.3, 0, 0.5], [side * 0.4, 0.24, 0.5]])
    a = envelope(points, pivot, open_base=False)
    b = envelope(points, pivot, open_base=True)
    assert b.volume() > a.volume()
    cylinder = (
        mf.Manifold.cylinder(0.1, 0.12, -1, 256, True)
        .rotate([0, 90, 0])
        .translate(pivot)
    )
    assert (cylinder - a).volume() == pytest.approx(0)
    with pytest.raises(ValueError):
        envelope(points, -pivot, open_base=True)
