import numpy as np
from private_studio.eye_exposure import muzzle, exposure, confirmed, strokes


def test_muzzle_rejects_two_possible_landmarks():
    frame = np.full((160, 200, 4), 255, np.uint8)
    eyes = np.array([[50, 20], [150, 20]])
    frame[44:51, 80:90, :3] = 0
    assert muzzle(frame, eyes) is None
    frame[44:51, 110:120, :3] = 0
    assert muzzle(frame, eyes)[1] == "pair"
    frame[65:74, 88:112, :3] = 0
    assert muzzle(frame, eyes) is None
    frame[44:51, :, 3] = 0
    assert muzzle(frame, eyes)[1] == "center"


def test_occluded_and_offscreen_samples_do_not_count():
    depth = np.zeros((512, 512, 4))
    depth[256, 256, 3] = 1
    _, visible = exposure(
        np.array([[0.0, 0, 0], [0.0, 0, 1], [2.0, 0, 0], [0.5, 0, 0]]), np.eye(4), depth
    )
    assert visible.tolist() == [True, False, False, False]


def test_rejects_partial_or_displaced_replacement():
    clear = np.full((50, 100, 4), 255, np.uint8)

    def trace(xs):
        f = clear.copy()
        for x in xs:
            f[21:25, x : x + 5, :3] = 0
        return f

    group = dict(front=[1, 2], left=[1], right=[1], front_left=[1], front_right=[1])
    rows = [
        (
            role,
            None,
            trace([10, 30, 60, 80]),
            np.array([[30, 21, 5, 4], [60, 21, 5, 4]]),
        )
        for role in group
    ]
    blank = [clear] * 5
    pair = trace([30, 60])
    single = trace([30])
    frames = [pair] + [single] * 4
    assert confirmed(rows, group, blank, frames)
    assert not confirmed(rows, group, blank, frames[:-1])
    for bad in [clear, pair]:
        assert not confirmed(rows, group, blank, frames[:-1] + [bad])
    assert not confirmed(rows, group, blank, [trace([3, 85])] + frames[1:])
    assert not strokes(pair, pair)


def test_center_error_pairs_by_side_and_refuses_missing_strokes():
    from private_studio.eye_exposure import center_error

    seen = [dict(center=[13, 14]), dict(center=[50, 10])]
    assert center_error([[50, 10], [10, 10]], seen) == 2.5
    assert center_error([[10, 10]], seen) is None
    assert center_error([], []) is None
