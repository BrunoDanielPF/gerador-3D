import numpy as np
import pytest
from private_studio.support_fit import fit_aspect, interval, shift
from scripts.beta_support_paint import prior_errors


def test_prior_region_uses_fixed_reference():
    ref = np.array([[[0, 0, 0, 255], [165, 107, 56, 255], [0, 0, 0, 0]]], np.uint8)
    old = np.tile([165, 107, 56, 255], (1, 3, 1))
    assert prior_errors(ref, old, ref) == [1, 109.33333, 0.0]
    assert prior_errors(ref, ref, old) == [0, None, None]


def test_aspect_known_dimensions():
    vertices = np.array(
        [[x, y, z] for x in (-1, 1) for y in (0, 2) for z in (-0.5, 0.5)]
    )
    bases = [
        np.array([[np.cos(a), 0, -np.sin(a)], [0, 1, 0]])
        for a in np.arange(8) * np.pi / 4
    ]
    ratios = []
    for b in bases:
        dims = np.ptp(vertices * [0.9, 1, 1.13] @ b.T, axis=0)
        ratios.append(dims[0] / dims[1])
    assert np.allclose(fit_aspect(vertices, bases, ratios), [0.9, 1.13], atol=1e-5)
    with pytest.raises(ValueError):
        fit_aspect(vertices, bases[:4], ratios[:4])


def test_interval_reject_background():
    row = np.array([1, 1, 0, 1, 1, 1], bool)
    assert interval(row, -1) is None
    assert interval(row, 2) is None
    assert interval(row, 6) is None
    assert interval(row, 0) == (0, 1)
    assert interval(row, 5) == (3, 5)


def test_independent_directions_required():
    obs = [([1, 0], 0.01, 1.1), ([-1, 0], -0.01, 0.8)]
    assert shift(obs * 2, 1) is None
    result = shift(obs + [([0, 1], -0.02, 1.2)], 1)
    assert np.allclose(result[0], [0.01, -0.02])
    assert np.isclose(result[1], 1.1)
