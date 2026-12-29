import numpy as np
from private_studio.eye_patch import anchors, erase_satellites, ROLES
from scripts.beta_eye_patch import passes


def test_confirmation():
    def eye(x):
        return dict(score=0.6, label="eye", box=[x - 4, 120, x + 4, 128])

    views = dict(front=[eye(244), eye(268)], front_left=[eye(248)], front_right=[])
    assert anchors(views) is None
    views["front_right"] = [eye(264)]
    assert anchors(views)
    views["front"][0]["score"] = 0.1
    assert anchors(views) is None


def test_strays_require_bilateral_evidence():
    ref = np.full((512, 512, 4), 255, np.uint8)
    uv = np.indices((80, 80)).reshape(2, -1).T + 180
    xyz = np.column_stack((uv, np.ones(len(uv))))
    rgb = np.full((len(uv), 3), 160, np.uint8)
    centers = []
    for x in [200, 240]:
        ref[197:204, x - 3 : x + 4, :3] = 20
        rgb[(np.abs(uv - [x, 200]) <= 1).all(1)] = 20
        centers.append((np.array([x, 200]), np.array([8, 8])))
    expected = rgb.copy()
    for x in [192, 248]:
        rgb[((uv >= [x, 190]) & (uv < [x + 2, 194])).all(1)] = 20
        output = erase_satellites(xyz, uv, rgb, centers, ref, 1)
        assert np.array_equal(output, rgb if x == 192 else expected)
    assert np.array_equal(erase_satellites(xyz, uv, rgb, centers[:1], ref, 1), rgb)


def test_guard():
    assert not passes({}, {})
    assert not passes({"front": None}, {})
    scores = {k: [[10, 0.2]] * 3 + [[9, 0.19]] for k in ROLES}
    checks = {k: dict(compared=50, changed=0) for k in ROLES}
    assert passes(scores, checks)
    checks["front"]["changed"] = 1
    assert not passes(scores, checks)
    checks["front"]["changed"] = 0
    scores["front"][-1] = [8, 0.21]
    assert not passes(scores, checks)
