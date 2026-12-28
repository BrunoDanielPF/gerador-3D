import numpy as np
import pytest
from private_studio.visible_fill import accumulate, consensus


def test_empty_and_mixed_samples_do_not_vote():
    rgb, w = accumulate(
        np.array([0, 0, 1, 1]), np.array([[0] * 3, [255] * 3, [30] * 3, [32] * 3]), 3
    )
    assert w.tolist() == [0, 2, 0]
    assert rgb[1].tolist() == [31] * 3


def test_agreement_preserves_single_camera_sample_and_rejects_ties():
    rgb = np.zeros((8, 3, 3), "f")
    rgb[0] = [150, 55, 13]
    rgb[1] = [148, 58, 16]
    rgb[2] = [10, 12, 199]
    weights = np.zeros((8, 3))
    weights[:3] = [[5, 2, 0], [3, 2, 0], [2, 4, 0]]
    result, use = consensus(rgb, weights)
    assert use.tolist() == [True, False, False]
    np.testing.assert_array_equal(result[0], rgb[0, 0])


def test_missing_views_and_weak_votes():
    with pytest.raises(ValueError):
        consensus(np.zeros((7, 2, 3)), np.zeros((7, 2)))
    weights = np.zeros((8, 1))
    weights[0] = 1
    assert not consensus(np.zeros((8, 1, 3)), weights)[1].any()
