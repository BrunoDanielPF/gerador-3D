import numpy as np
import pytest
from private_studio.patterns import select, tangents


def test_shared_direction():
    a = np.full((8, 5, 5, 3), 155, np.uint8)
    weights = np.zeros((8, 5))
    weights[0] = 0.75
    weights[1] = 0.6
    a[0, :, 1] = 25
    a[1, 0, 1] = 30
    a[1, 1, 2] = 25
    a[1, 2, 1] = 245
    a[1, 3, 1] = 25
    weights[1, 3] = 0
    a[1, 4, 1] = 25
    a[1, 4, 0] = 195
    rgb, use = select(a, weights)
    assert use.tolist() == [True, False, False, False, False]
    assert np.array_equal(rgb[0], a[0, 0, 0])
    with pytest.raises(ValueError):
        select(a[:-1], weights[:-1])


def test_axes():
    normals = np.array([[1.0, 0, 0], [0, 1, 0], [0, 0, -2], [0.3, -0.2, 0.4]])
    n, p = tangents(normals)
    assert np.allclose((p * n[:, None]).sum(2), 0)
    assert np.allclose(np.linalg.norm(p[:, 1:], axis=2), 1)
    assert np.allclose(p[:, 1], -p[:, 2])
    assert np.allclose(p[:, 3], -p[:, 4])
    assert np.allclose((p[:, 1] * p[:, 3]).sum(1), 0)
