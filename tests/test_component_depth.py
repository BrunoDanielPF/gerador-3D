import numpy as np
from app.component_depth import project, ray_limits, join_fields


def test_depth_crossing_requires_remaining_views():
    cams = {i: (None, np.eye(4)) for i in range(8)}
    masks = {i: np.ones((200, 200), bool) for i in cams}
    p = np.zeros((1, 3))
    np.testing.assert_allclose(project(p, np.eye(4), 200), [[100, 100]])

    def limits():
        return ray_limits(p, [-2, 0, 0], cams, masks, 0, 1)

    assert not limits()[2].any()
    masks[0][:] = False
    masks[7][:, :101] = False
    _, dist, valid = limits()
    assert valid.all()
    np.testing.assert_allclose(dist, [0.01])
    masks[3][:] = False
    assert not limits()[2].any()


def test_weld_and_stationary_boundary():
    points = np.repeat(np.eye(3)[:2], 2, axis=0)
    result = join_fields(
        points, [np.array([[1, 0, 0], [0, 0, 0]]), np.array([[1, 0, 0], [3, 0, 0]])]
    )
    np.testing.assert_allclose(result, [[0, 0, 0], [0, 0, 0], [2, 0, 0], [2, 0, 0]])
