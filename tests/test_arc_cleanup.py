import numpy as np
import pytest
from private_studio.arc_cleanup import arc, pairs, transfer, erase


def strokes():
    x = np.linspace(-6, 6, 24)
    return [
        [
            np.stack([100 + x + side * dx, 100 + x**2 / 9, np.full_like(x, z)], 1)
            for side in [-1, 1]
        ]
        for dx, z in [(30, 70), (44, 45)]
    ]


def test_two_pairs_but_not_one_or_inverted_arcs():
    points = np.concatenate([s for pair in strokes() for s in pair])
    eyes = np.array([[70, 100], [130, 100]])
    gray = np.full(len(points), 25)
    assert pairs(points, gray, eyes, 12)
    assert not pairs(points[:48], gray[:48], eyes, 12)
    assert not arc(points[:24] * [1, -1, 1], 12)


def test_transfer_needs_dark_support_for_every_stroke():
    master = strokes()
    coarse = np.concatenate([s[::2] for pair in master for s in pair])
    gray = np.full(len(coarse), 60)
    assert transfer(coarse, gray, master, 512)
    gray[:12] = 200
    assert transfer(coarse, gray, master, 512) is None


def test_no_erase_near_protected_mark():
    xyz = strokes()[0][0]
    with pytest.raises(ValueError, match="protected"):
        erase(xyz, np.ones_like(xyz), np.array([0]), np.array([1]))
