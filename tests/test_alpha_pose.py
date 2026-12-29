import numpy as np
import pytest
from private_studio.alpha_pose import shift, adjust, iou, overlay


def test_registration_direction_limits_and_ties():
    m = np.zeros((64, 64), bool)
    m[12:36, 22:50] = True
    ref = np.roll(m, (4, -7), (0, 1))
    np.testing.assert_array_equal(shift(m, ref), [-7, 4])
    np.testing.assert_array_equal(shift(m, ref, 3), [-3, 3])
    np.testing.assert_array_equal(shift(m, np.ones_like(m)), [0, 0])
    np.testing.assert_array_equal(shift(m, ~np.ones_like(m)), [0, 0])
    assert 0 < iou(m, ref) < 1
    with pytest.raises(ValueError):
        shift(m, ref[1:])


def test_pitch_preserves_center_and_scale():
    mat = np.eye(4)
    mat[:3, :3] *= 0.54
    center = np.array([2, 3, -4])
    tilted = adjust(mat, center, 4)
    p = np.r_[center, 1]
    np.testing.assert_allclose(mat @ p, tilted @ p)
    np.testing.assert_allclose(
        tilted[:3, :3] @ tilted[:3, :3].T, 0.54**2 * np.eye(3), atol=1e-8
    )
    np.testing.assert_allclose(adjust(tilted, center, -4), mat, atol=1e-8)


def test_distinct_mask_directions():
    ref = np.zeros((2, 2, 4), dtype=np.uint8)
    vis = np.zeros_like(ref, dtype=float)
    ref[:, 0, 3] = 255
    vis[1, :, 3] = 1
    assert len(np.unique(overlay(ref, vis).reshape(-1, 3), axis=0)) == 4
