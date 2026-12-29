import numpy as np
from private_studio.depth_edges import shifts
from scripts.beta_review import first_attempt, verdict


def test_corresponding_internal_step():
    depth = np.zeros((96, 96, 4), "f")
    depth[:, :, 3] = 1
    depth[:, 48:, 2] = 0.25
    img = np.full(depth.shape, 255, "uint8")
    img[:, 54:, 1] = 0
    field = shifts(depth, img)
    assert 2 < field[48, 47, 0] < 6
    assert abs(field[48, 47, 1]) < 0.01
    assert not field[48, 15].any()
    assert not shifts(depth, np.full_like(img, 255)).any()
    img[:, :, 3] = 0
    assert not shifts(depth, img).any()


def test_interrupted_attempt_cannot_pass_after_retry():
    row = dict(id="a", sheet_sha256="abc")
    record = {
        "id": "a",
        "source.png": "abc",
        "stage": "interrupted",
        "retry": "diagnostic_only",
    }
    retry = dict(id="a", technical=True, godot=True)
    assert verdict(row, first_attempt(row, retry, [record]), None) == "failed"
    assert first_attempt(dict(row, sheet_sha256="new"), retry, [record]) is retry
    assert first_attempt(row, None, [record])["stage"] == "interrupted"
