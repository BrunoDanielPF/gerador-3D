import numpy as np
import pytest
from private_studio.heading import direction


def masks():
    shape = np.zeros((8, 10, 10), bool)
    shape[:4, :, :6] = True
    shape[4:, :, 4:] = True
    return shape


def test_inverted_and_correct():
    a = masks()
    assert direction(a, np.roll(a, 4, axis=0))["rotate"]
    assert not direction(a, a)["suspect"]
    assert not direction(np.ones_like(a), np.ones_like(a))["rotate"]


def test_facing_loss_blocks_automatic_correction():
    a = masks()
    b = np.roll(a, 4, axis=0)
    # Both front and back are already correct. Swapping them must count as a loss.
    b[[0, 4]] = a[[0, 4]]
    result = direction(a, b)
    assert result["suspect"] and not result["rotate"]
    b[2] = a[2]
    assert not direction(a, b)["suspect"]


def test_missing_data():
    a = masks()
    with pytest.raises(ValueError):
        direction(a[:4], a)
    a[0] = False
    with pytest.raises(ValueError):
        direction(a, a)
