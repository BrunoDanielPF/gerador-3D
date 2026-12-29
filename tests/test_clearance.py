import numpy as np
import trimesh
import pytest
from private_studio.clearance import cut, shade, measure

PARAMS = [0.4, 0.5, -0.5, 0.1, 0.1, 0.15]


def test_reference_gap():
    mask = np.zeros((100, 120), bool)
    mask[15:70, 10:111] = True
    mask[60:80, 18:35] = mask[60:80, 85:102] = True
    assert measure(mask) == pytest.approx(0.1)
    mask[:, 60] = False
    with pytest.raises(ValueError, match="support"):
        measure(mask)


def sample():
    box = trimesh.creation.box([0.2, 0.8, 0.25])
    box.apply_translation([0.4, 0.4, 0.5])
    props = np.zeros((8, 13), dtype="f")
    props[:, :3] = box.vertices
    props[:, 9] = 1
    return props, box.faces


def test_closed_cut():
    pts, f = sample()
    new, faces, stats = cut(pts, f, 0.01, PARAMS, [0.2, 0.8])
    solid = trimesh.Trimesh(new[:, :3], faces)
    assert solid.is_volume
    assert stats["removed_volume"] == pytest.approx(0.0125, abs=1e-5)
    assert new[:, 1].min() == pytest.approx(0.01)
    with pytest.raises(ValueError, match="Unsafe"):
        cut(pts, f, 0.2, PARAMS, [0.2, 0.8])
    pts[0, 0] = 0
    with pytest.raises(ValueError, match="Unrelated"):
        cut(pts, f, 0.01, PARAMS, [0.2, 0.8])


def test_fixed_material_only():
    pts, f = sample()
    new, faces, stats = shade(pts, f, 0.01, PARAMS, [0.2, 0.8])
    assert stats["shaded"] == 2
    np.testing.assert_array_equal(new[faces, :3], pts[f, :3])
    np.testing.assert_array_equal(new[faces, 5:], pts[f, 5:])
    high = (pts[f, 1] > 0.01).any(1)
    np.testing.assert_array_equal(new[faces[high]], pts[f[high]])
