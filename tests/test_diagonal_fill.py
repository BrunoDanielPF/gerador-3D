import numpy as np
import pytest
from private_studio.diagonal_fill import admissible, project, FALLBACK


def test_only_confirmed_unobserved_prior_can_change():
    rgb = np.tile(FALLBACK, (1, 6, 1)).astype("uint8")
    rgb[0, 4, 1] += 1
    seen, missing, protected, diagonal = np.zeros((4, 1, 6), bool)
    seen[0, 1] = True
    missing[:] = True
    missing[0, 2] = False
    protected[0, 3] = True
    diagonal[0, :5] = True
    assert admissible(rgb, seen, missing, protected, diagonal).tolist() == [
        [True, False, False, False, False, False]
    ]
    with pytest.raises(ValueError):
        admissible(rgb, seen, missing, protected, diagonal.astype("uint8"))
    with pytest.raises(ValueError):
        admissible(rgb, seen, missing, protected, diagonal[:, :2])


def test_require_named_cardinal_and_oblique_views():
    for keys in [
        [],
        ["front", "left", "right", "back"],
        [
            "front",
            "left",
            "right",
            "back",
            "front_left",
            "front_right",
            "back_left",
            "top",
        ],
    ]:
        with pytest.raises(ValueError, match="camera"):
            project(None, dict.fromkeys(keys), None)
