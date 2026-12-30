import numpy as np
import pytest
from PIL import Image
from private_studio.flow_paint import (
    CARDINALS,
    checked,
    registration,
    transfer,
    gaps_only,
)


def test_reject_inconsistent_occluded_and_folded_vectors():
    forward = np.zeros((64, 64, 2), "f")
    forward[:, :, 0] = 4
    reverse = -forward.copy()
    valid = np.ones((64, 64), bool)
    reverse[24:28, 20:35] = 0
    opaque = valid.copy()
    opaque[35:47, 26:40] = False
    forward[8, 12, 0] = 6
    xy, ok = checked(forward, reverse, valid, opaque)
    assert ok[12, 12] and np.all(xy[12, 12] == [16, 12])
    assert not ok[24, 18] and not ok[40, 24]
    assert not ok[8, 13] and not ok[50, 63]


def test_translation_roundtrip():
    rng = np.random.default_rng(48)
    rgb = rng.integers(0, 255, (128, 128, 3), dtype=np.uint8)
    ref = np.dstack((np.roll(rgb, 4, axis=1), np.full((128, 128), 255, np.uint8)))
    xy, ok = registration(rgb, ref[:, :, 3] > 0, ref)
    assert ok[30:98, 30:98].mean() > 0.95
    np.testing.assert_allclose(xy[64, 64], [68, 64], atol=0.25)


def test_transfer_no_diagonal_leakage_and_no_support():
    uv = np.zeros((64, 64, 4), "f")
    ref = np.zeros((64, 64, 4), np.uint8)
    base = np.full((64, 64, 3), 137, np.uint8)
    views = {k: (uv, ref) for k in CARDINALS}
    textures, votes = transfer(base, views)
    assert not any(votes.values())
    for tex in textures.values():
        np.testing.assert_array_equal(tex, base)
    with pytest.raises(ValueError):
        transfer(base, dict(views, front_left=(uv, ref)))


def test_gap_repair_requires_confirmed_missing_texel():
    base = np.array([[[165, 107, 56]] * 4], np.uint8)
    filled = base.copy()
    filled[0, 0] = 123
    candidate = np.full_like(filled, 150)
    diagnostic = np.array(
        [[[56, 63, 76], [38, 165, 89], [255, 30, 20], [0, 0, 0]]], np.uint8
    )
    out = np.array(
        gaps_only(
            Image.fromarray(base),
            Image.fromarray(filled),
            Image.fromarray(candidate),
            diagnostic,
        )
    )
    assert np.all(out[0, 0] == 150)
    np.testing.assert_array_equal(out[0, 1:], base[0, 1:])
    filled[0, 1] = 0
    with pytest.raises(ValueError):
        gaps_only(base, filled, candidate, diagnostic)


def test_diagonal_veto_cannot_choose_a_runner_up():
    from private_studio.flow_paint import choose, verify, DIAGONALS

    rows = {
        k: dict(original=[10, 4], direct=[6, 3], flow=[8, 3], tone=[9, 4])
        for k in (*CARDINALS, *DIAGONALS)
    }
    assert choose(rows) == verify(rows) == "direct"
    rows["back_left"]["direct"] = [1, 4.01]
    assert choose(rows) == "direct"
    assert verify(rows) == "original"
    rows["back_left"]["direct"] = [1, np.nan]
    with pytest.raises(ValueError):
        verify(rows)
    del rows["back_left"]
    with pytest.raises(KeyError):
        verify(rows)
