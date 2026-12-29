import numpy as np
import pytest
from private_studio.eye_rays import measure, minimax, tracks
from private_studio.eye_depth import transform


def setup():
    front = np.eye(4)
    side = front[[2, 1, 0, 3]]
    matrices = {"front": front, "left": side}
    targets = {r: (np.full(2, 255.5), np.ones(2)) for r in matrices}
    depths = {r: np.zeros((512, 512, 4), dtype="f") for r in matrices}
    for d in depths.values():
        d[256, 256, 3] = 1
    return targets, matrices, depths


def test_visible_point_and_occlusion():
    t, m, d = setup()
    assert measure(t, m, d)["state"] == "supported"
    d["left"][256, 256, 0] = 0.5
    result = measure(t, m, d)
    assert result["state"] == "surface_unconfirmed"
    assert result["surface"] is None


def test_free_fit_detects_incompatible_vertical_observations():
    t, m, d = setup()
    t["left"][0][1] += 6
    row = measure(t, m, d)
    assert row["state"] == "inconsistent_views"
    assert row["free"]["error"] == pytest.approx(3)
    m["left"] = m["front"]
    with pytest.raises(ValueError):
        minimax(t, m)


def test_identity_from_frontal_order_and_camera_side():
    a, b = [dict(center=[x, 10], box=[x, 10, 4, 6]) for x in (10, 30)]
    g = dict(front=[a, b], left=[a], right=[b], front_left=[a, b], front_right=[b])
    first, second = tracks(g, {r: (2, np.array([0, 1])) for r in g})
    assert set(first) == {"front", "right", "front_left", "front_right"}
    assert set(second) == {"front", "left", "front_left"}
    np.testing.assert_array_equal(second["front_left"][0], [60, 21])


@pytest.mark.parametrize("mode", ["regional", "joined"])
def test_depth_keeps_frontal_coordinates(mode):
    plan = dict(
        anchors=[[-1, 1, 0], [1, 1, 0]], size=1, ray=[0, 0, 1], offsets=[-0.4, -0.4]
    )
    v = np.array([[-1, 1, 0], [1, 1, 0], [0, 20, 0]], dtype=float)
    revised, gradient = transform(v, plan, mode)
    np.testing.assert_array_equal(revised[:, :2], v[:, :2])
    assert revised[0, 2] == pytest.approx(revised[1, 2]) and revised[0, 2] < 0
    assert np.all(gradient[:, 2] > -0.75)
    np.testing.assert_allclose(revised[2], v[2], atol=1e-7)
