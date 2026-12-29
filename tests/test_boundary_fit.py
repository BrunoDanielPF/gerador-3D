import numpy as np
import pytest
from private_studio.boundary_fit import field


def test_boundary_warp_tapers_and_matches_edges_without_moving_core():
    mask = np.zeros((128, 128), bool)
    mask[20:100, 20:100] = True
    shifted = np.roll(mask, 5, axis=1)
    offsets = field(mask, shifted)
    assert offsets.dtype == np.float32
    assert np.all((offsets[60, [20, 99], 0] > 3) & (offsets[60, [20, 99], 0] < 7))
    assert np.allclose(offsets[60, [20, 99], 1], 0, atol=0.1)
    assert not offsets[50:70, 50:70].any()
    assert not field(mask, mask).any()
    assert not field(mask, ~mask).any()
    assert not field(mask, np.zeros_like(mask)).any()


def test_disconnected_edges_are_not_matched():
    mask = np.zeros((96, 96), bool)
    mask[10:24, 10:24] = True
    target = np.roll(mask, 50, axis=1)
    assert not field(mask, target).any()
    with pytest.raises(ValueError):
        field(mask, mask[:30])
    with pytest.raises(ValueError):
        field(mask, mask, reach=float("nan"))


def test_fit_anisotropic_dimensions_and_keep_longest_axis():
    from itertools import product
    from private_studio.aspect_fit import axes
    from private_studio.chassis_fit import project

    points = np.array(list(product([-1, 1], repeat=3)), float) * [1, 1.5, 2]
    expected = [0.83, 0.92, 1.0]
    original = points.copy()
    result = axes(points, project(points * expected))
    np.testing.assert_allclose(result, expected, atol=1e-5)
    np.testing.assert_array_equal(points, original)
    assert np.ptp(points * result, 0).max() == np.ptp(points, 0).max()
    for invalid in [np.zeros(8), np.ones(7), np.full(8, np.nan)]:
        with pytest.raises(ValueError):
            axes(points, invalid)


def test_choice_rejects_new_losses_and_incomplete_metrics():
    from scripts.beta_boundary_choice import choose

    base = np.ones((8, 5))
    current = base * 1.1
    candidate = base * 0.9
    assert choose(base, current, candidate)
    current[0] = base[0]
    candidate[0, 1] = 1.01
    assert not choose(base, current, candidate)
    with pytest.raises(ValueError):
        choose(base[:7], current[:7], candidate[:7])


def test_aspect_copy_requires_distinct_files_and_single_transform(tmp_path):
    from private_studio.aspect_fit import static_copy

    src = tmp_path / "model.glb"
    with pytest.raises(ValueError, match="target"):
        static_copy(src, src, tmp_path)
    with pytest.raises(ValueError, match="conflicting"):
        static_copy(src, tmp_path / "output.glb", tmp_path, scale=[1, 1, 1], chassis={})
