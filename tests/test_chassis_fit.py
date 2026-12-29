import numpy as np
import pytest
from private_studio.chassis_fit import project, transform, fit


def test_wheel_spin_commutes():
    theta = np.linspace(0, 2 * np.pi, 33)
    center = np.array([0.35, 0.2, 0.6])
    wheel = center + np.column_stack(
        [np.zeros_like(theta), 0.2 * np.cos(theta), 0.2 * np.sin(theta)]
    )
    before = wheel.copy()
    changed = transform(wheel, [0.8, 0.75], 0.42)
    axis = transform(center, [0.8, 0.75], 0.42)
    np.testing.assert_allclose(changed - axis, wheel - center)
    np.testing.assert_array_equal(before, wheel)
    assert axis[0] == pytest.approx(0.28)


def test_fit_eight_views():
    points = np.array(
        [[x, y, z] for x in [-0.5, 0.5] for y in [0, 0.8] for z in [-1, 1]]
    )
    target = project(transform(points, [0.85, 0.88], 0.3))
    result = fit(points, target, 0.3)
    assert np.linalg.norm(result["final"]) < 0.2 * np.linalg.norm(result["initial"])
    np.testing.assert_allclose(fit(points, project(points), 0.3)["scale"], [1, 1])
    for bad in (target[:7], target * np.nan, np.zeros(8)):
        with pytest.raises(ValueError):
            fit(points, bad, 0.3)
    for scale in ([1, -1], [1, 1.7], [np.nan, 1]):
        with pytest.raises(ValueError):
            transform(points, scale, 0.3)
