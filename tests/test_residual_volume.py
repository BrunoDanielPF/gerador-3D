import numpy as np
import trimesh
import pytest
from app.residual_volume import carve, hull, overlaps, ownership
from app.volume_export import append_parts, read_parts


def test_label_extension_stops_at_distance_and_background():
    ids = np.zeros((100, 100), int)
    ids[50, 40] = 1
    ids[50, 60] = 2
    mask = np.ones_like(ids, bool)
    mask[50, 41] = False
    labels = ownership(ids, mask)
    assert labels[50, 41] == 0 and labels[50, 43] == 1 and labels[50, 58] == 2
    assert labels[0, 0] == 0
    assert not ownership(np.zeros_like(ids), mask).any()


def test_requires_complete_orbit():
    with pytest.raises(ValueError):
        list(carve(None, [], None, {}, {}, {}))


def test_reject_disconnected_and_duplicate():
    f = np.zeros((16, 16, 16), bool)
    f[:5, :5, :5] = True
    part = hull(f, np.zeros(3), 0.1)
    assert part.is_volume
    assert overlaps(part, part.copy().apply_translation([0.1, 0, 0]))
    assert not overlaps(part, part.copy().apply_translation([1, 0, 0]))
    f[10:, 10:, 10:] = True
    assert hull(f, np.zeros(3), 0.1) is None


@pytest.mark.parametrize("texture", [True, False])
def test_separate_painted_glb(tmp_path, texture):
    original = tmp_path / "source.glb"
    out = tmp_path / "new.glb"
    trimesh.creation.box().export(original)
    part = trimesh.creation.icosphere(subdivisions=1)
    part.visual.vertex_colors = [14, 100, 233, 255]
    append_parts(original, out, [("ear", part)], texture)
    (recovered,) = read_parts(out, texture)
    assert recovered.is_volume
    np.testing.assert_allclose(recovered.vertices, part.vertices, atol=1e-6)
    np.testing.assert_array_equal(
        recovered.visual.vertex_colors, part.visual.vertex_colors
    )
    assert len(trimesh.load(out, force="scene").geometry) == 2
