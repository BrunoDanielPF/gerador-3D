import numpy as np
import pytest
from private_studio.eye_band import pairs, weight, project, witnesses
from private_studio.eye_depth import transform


def face():
    ref = np.full((512, 512, 4), 255, np.uint8)
    for x in [225, 285]:
        ref[180:198, x - 7 : x + 7, :3] = 25
        ref[140:162, x - 10 : x + 10, :3] = 25
    return ref


def test_lower_mark_pair_preferred_over_hat():
    frame = face()
    matches = pairs(frame, dict(width=130, row=240, center=255))
    assert len(matches) == 2
    centers, size = matches[0]
    assert size == 18 and centers[0, 1] > 180
    frame[:, :, 3] = 0
    assert not pairs(frame, dict(width=130, row=240, center=255))


def test_band_connects_bridge_not_temple():
    centers = np.array([[225, 190], [285, 190]])
    points = np.array([[225, 190], [256, 190], [285, 190], [330, 190], [225, 144]])
    separate = weight(points, centers, 18, False)
    assert 0 < separate[1] < 0.1
    np.testing.assert_array_equal(separate[[0, 2, 3, 4]], [1, 1, 0, 0])
    np.testing.assert_array_equal(weight(points, centers, 18, True), [1, 1, 1, 0, 0])
    with pytest.raises(ValueError):
        weight(points, centers, 0, True)


def test_both_obliques_must_agree():
    frame = face()
    xyz = np.array([[-31 / 256, 67 / 256, 0], [29 / 256, 67 / 256, 0]])
    data = {key: (frame, None, np.eye(4)) for key in ["front_left", "front_right"]}
    assert witnesses(data, xyz, 18)
    data["front_right"] = (np.zeros_like(frame), None, np.eye(4))
    assert not witnesses(data, xyz, 18)


@pytest.mark.parametrize("mode", [True, False, "adaptive"])
def test_front_projection_fixed_and_uv_seams_do_not_open(mode):
    ray = np.array([0, 0.14, 1.0])
    ray /= np.linalg.norm(ray)
    plan = dict(
        ray=ray,
        size=0.08,
        anchors=[[-0.13, 1.15, 0.1], [0.13, 1.15, 0.1]],
        offsets=[-0.05, -0.05],
        slopes=[0.5, 0],
        shifts=[-0.05, 0],
    )
    points = np.array(
        [[-0.13, 1.15, 0.1], [0.13, 1.15, 0.1], [0, 0, 0], [-0.13, 1.15, 0.1]]
    )
    new, gradient = transform(points, plan, mode)
    np.testing.assert_array_equal(new[0], new[-1])
    assert np.linalg.norm(new[0] - points[0]) > 0.01
    assert np.linalg.norm(new[2] - points[2]) < 1e-10
    assert np.min(1 + gradient @ ray) > 0.25
    matrix = np.eye(4)
    matrix[1, :3] = [0, ray[2], -ray[1]]
    np.testing.assert_allclose(project(new, matrix), project(points, matrix), atol=1e-8)
