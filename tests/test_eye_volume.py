import numpy as np
import pytest
from private_studio.eye_volume import deform, estimate, transport_frame
from private_studio.eye_rays import project


def test_fit_requires_correspondences_and_recovers_symmetric_shift():
    pts = np.array([[-0.2, 1.6, 0.3], [0.2, 1.6, 0.3]])
    target = pts + [[0.03, 0.05, -0.1], [-0.03, 0.05, -0.1]]
    group, matrices, transforms = {}, {}, {}
    for name, angle in zip(
        ["front", "left", "right", "front_left", "front_right"], [0, 90, -90, 45, -45]
    ):
        m = np.eye(4)
        m[0, :3] = [np.cos(np.deg2rad(angle)), 0, -np.sin(np.deg2rad(angle))]
        matrices[name] = m
        transforms[name] = (1, np.zeros(2))
        group[name] = [
            dict(center=project(p, m), box=[0, 0, 2, 2])
            for i, p in enumerate(target)
            if name == "front" or name.endswith(("right", "left")[i])
        ]
    fit = estimate(pts, group, transforms, matrices)
    np.testing.assert_allclose(fit["shift"], [-0.03, 0.05, -0.1])
    del group["left"]
    assert estimate(pts, group, transforms, matrices) is None


def test_body_lock_and_continuous_uv_boundaries():
    plan = dict(center=[0, 1.6, 0.3], width=0.4, shift=[-0.03, 0.05, -0.1])
    v = np.array([[0.2, 1.6, 0.3], [0.2, 1.6, 0.3], [0.2, 0.85, 0.3]])
    out = deform(v, plan, 0.4)
    np.testing.assert_array_equal(out[0], out[1])
    np.testing.assert_array_equal(out[2], v[2])
    np.testing.assert_allclose(out[0], [0.188, 1.62, 0.26])
    np.testing.assert_array_equal(deform(v, plan, 0.4, True)[:, :2], v[:, :2])


def test_tangent_handedness_and_fold_guard():
    v = np.eye(3)
    n = np.tile([0.0, 1.0, 0.0], (3, 1))
    t = np.tile([1.0, 0.0, 0.0, -1.0], (3, 1))
    active = np.array([True, True, False])
    transport_frame(
        v, n, t, active, lambda x: x @ np.array([[1, 0.1, 0], [0, 1, 0], [0, 0, 1]])
    )
    np.testing.assert_allclose((n * t[:, :3]).sum(1), 0, atol=1e-9)
    np.testing.assert_allclose(t[:, 3], -1.0)
    np.testing.assert_allclose(t[2], [1, 0, 0, -1])
    with pytest.raises(ValueError, match="Folded"):
        transport_frame(v, n, t, active, lambda x: -x)
