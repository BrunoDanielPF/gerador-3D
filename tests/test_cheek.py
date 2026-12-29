import numpy as np
import pytest
from private_studio.cheek import chord, compare, safe_fraction, check
from private_studio.eye_depth import transform


def test_signed_sag_ignores_edges_and_occlusion():
    valid = np.ones((21, 21), bool)
    depth = np.zeros(valid.shape)
    depth[10, 10] = -3
    for axis in [0, 1]:
        result = chord(depth, valid, 4, axis)
        assert result[10, 10] == 3
        assert np.isnan(result[0, 0])
        assert chord(-depth, valid, 4, axis)[10, 10] == 0
    valid[10, 6] = False
    assert np.isnan(chord(depth, valid, 4, 1)[10, 10])


def test_protect_muzzle_and_reject_missing_face():
    before = np.zeros((128, 128, 4))
    before[:, :, 3] = 1
    after = before.copy()
    after[80, 64, 2] = 0.125
    eyes = [[44, 64], [84, 64]]
    assert compare(before, after, np.eye(4), eyes)["muzzle_max"] == 32
    after[:, :, 3] = 0
    with pytest.raises(ValueError):
        compare(before, after, np.eye(4), eyes)


def test_orientation_limits_displacement():
    p = np.array([[0.0, 0, 0], [1, 0, 0], [0, 1, 0]])
    f = np.array([[0, 1, 2]])
    assert safe_fraction(p, f, p) == 1
    b = p.copy()
    b[2, 1] = -2
    a = safe_fraction(p, f, b)
    assert (p + a * (b - p))[2, 1] == pytest.approx(0.1)
    with pytest.raises(ValueError):
        safe_fraction(p * 0, f, p)


def test_rim_respects_center_and_back_and_gain():
    plan = dict(
        anchors=[[-0.8, 0, 0], [0.8, 0, 0]], ray=[0, 0, 1], size=1, offsets=[-0.6, -0.6]
    )
    xyz = np.array([[-0.8, 0, 0], [0.8, 0, 0], [0, -0.2, 0], [0.8, 0, -2]])
    v, _ = transform(xyz, plan, "rim")
    half, _ = transform(xyz, dict(plan, rim_gain=0.5), "rim")
    np.testing.assert_allclose(v[2:], xyz[2:])
    assert v[0, 2] == v[1, 2] < 0
    np.testing.assert_allclose(half, (xyz + v) / 2)
    with pytest.raises(ValueError):
        transform(xyz, dict(plan, rim_gain=1.1), "rim")


def test_outline_and_each_eye_independent():
    ref = dict(iou=dict(front=0.8, left=0.8), errors=[1, 2])
    trial = dict(
        iou=dict(front=0.9, left=0.79), errors=[1, 1], muzzle_max=0, inward_p95=0
    )
    assert check(ref, trial) == ["outline", "eyes"]
