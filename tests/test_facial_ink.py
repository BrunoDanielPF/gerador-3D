import numpy as np
from private_studio.facial_ink import locate, regions, whiskers


def test_whiskers_require_both_profiles():
    refs = {}
    group = {}
    for role, sign in [("left", 1), ("right", -1)]:
        ref = np.full((100, 100, 4), 255, np.uint8)
        group[role] = [dict(center=[50, 40], box=[40, 35, 20, 10])]
        for y in (47, 57):
            x = 50 + sign * 18
            ref[y : y + 4, x - 7 : x + 7, :3] = 0
        refs[role] = ref
    assert whiskers(refs, group)
    refs["right"][47:51, :, :3] = 255
    assert not whiskers(refs, group)


def test_regions_exclude_back_and_protect_ink_only_on_cheeks():
    points = np.array(
        [[0, 0, 0], [0, 0.55, 0], [0, 0, -1], [0.8, 0.05, -0.4], [-0.8, 0.15, -0.3]]
    )
    old = np.zeros((5, 3))
    old[4] = 240
    front, side = regions(points, old, np.zeros(3), 1, "pair", True)
    assert front.tolist() == [True, True, False, False, False]
    assert side.tolist() == [False, False, False, True, False]
    front, side = regions(points, old, np.zeros(3), 1, "center", False)
    assert not side.any() and front.sum() == 1


def test_low_contrast_must_be_stable_in_three_thresholds():
    eyes = np.array([[30.0, 30.0], [130.0, 30.0]])
    frame = np.full((140, 160, 4), 255, np.uint8)
    frame[52:61, 64:96, :3] = 83
    assert locate(frame, eyes, "center")[1] == "center"
    assert locate(frame, eyes, "pair") is None
    frame[52:61, 64:96, :3] = 93
    assert locate(frame, eyes, "center") is None
    frame[52:61, 64:96, :3] = 83
    frame[52:61, 96:109, :3] = 96
    assert locate(frame, eyes, "center") is None
