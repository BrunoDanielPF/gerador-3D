import numpy as np
import pytest
from private_studio.mark_residual import dark_features, tap, corrections


def test_relative_contrast_keeps_large_eye_and_excludes_background():
    ref = np.zeros((512, 512, 4), np.uint8)
    ref[80:420, 80:420] = [95, 73, 65, 255]
    ref[155:232, 210:290, :3] = 15
    ref[95:137, 80:123, :3] = 0
    ref[375:405, 185:265, :3] = 10
    mask = dark_features(ref)
    assert mask[155:232, 210:290].all()
    assert mask.sum() == 77 * 80
    ref[:, :, 3] = 0
    assert not dark_features(ref).any()


def test_bilinear_weights_reproduce_texel_centers():
    ids, w = tap(np.array([[0.375, 0.375], [0.5, 0.5]]), 4)
    np.testing.assert_array_equal(ids, [5, 6, 9, 10] * 2)
    np.testing.assert_allclose(w, [1, 0, 0, 0, 0.25, 0.25, 0.25, 0.25])


@pytest.mark.parametrize("outside", [False, True])
def test_only_visible_support_is_changed_and_other_views_vote(outside):
    coords = np.ones((32, 32, 4), np.float32)
    coords[:, :, :2] = -0.1 if outside else 0.375
    region = np.zeros((32, 32), bool)
    region[12:16, 12:16] = True
    frame = np.full((32, 32, 4), 255, np.uint8)
    samples = [
        ("front", frame, region, coords),
        ("left", frame, region & False, coords),
    ]
    ids, votes = corrections(samples, 4)
    if outside:
        assert not len(ids) and votes is None
    else:
        assert ids.tolist() == [5]
        assert len(votes) == 2
