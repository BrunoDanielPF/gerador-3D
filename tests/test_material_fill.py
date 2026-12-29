import numpy as np
import pytest
from private_studio.material_fill import match_strips, choose


@pytest.mark.parametrize("transpose", [False, True])
def test_preserve_gap_between_parallel_limbs(transpose):
    src = np.zeros((80, 80), bool)
    ref = src.copy()
    src[5:75, 10:20] = src[5:75, 26:36] = True
    ref[5:75, 12:22] = ref[5:75, 24:34] = True
    if transpose:
        src, ref = src.T, ref.T
    x, y = match_strips(src, ref)
    assert ref[y[src], x[src]].all()
    assert np.array_equal(src, ref[y, x] & src)
    a, b = (y, x) if transpose else (x, y)
    assert np.max(a[src & (a < 23)]) == 21
    assert np.min(a[src & (a > 23)]) == 24


def test_no_stretch_when_center_has_no_match():
    a = np.zeros((80, 80), bool)
    a[:, 20:29] = True
    x, y = match_strips(a, np.roll(a, 16, 1))
    iy, ix = np.indices(a.shape)
    np.testing.assert_array_equal(x, ix)
    np.testing.assert_array_equal(y, iy)


def test_require_two_compatible_cameras():
    colors = np.zeros((8, 3, 3), "f")
    colors[0] = [145, 90, 60]
    colors[1] = [143, 95, 65]
    colors[2] = [110, 5, 20]
    weights = np.zeros((8, 3), "f")
    weights[:3] = [[1, 1, 1], [0.7, 0, 0.8], [0.5, 0, 1.2]]
    paint, chosen = choose(colors, weights)
    assert chosen.tolist() == [True, False, False]
    np.testing.assert_array_equal(paint[0], colors[0, 0])


def test_white_material_is_not_a_hole_when_mesh_supports_it():
    from private_studio.material_fill import hole_mask

    img = np.zeros((80, 80, 4), dtype="uint8")
    img[10:30, 10:30] = 255
    img[40:60, 40:60] = 255
    mesh = np.zeros((80, 80), bool)
    mesh[10:30, 10:30] = True
    mesh[40:60, 40:41] = True
    holes = hole_mask(img, mesh)
    assert not holes[10:30, 10:30].any()
    assert holes[50, 50] and not holes[50, 40]
    assert not hole_mask(img, np.zeros_like(mesh)).any()


def test_near_prior_requires_missing_and_no_natural_brown():
    from private_studio.paint import soft_gaps, unsupported_prior, ANGLES, FALLBACK

    img = np.array([[FALLBACK + [2, 2, 2]] * 3 + [FALLBACK + 10]], dtype="uint8")
    assert soft_gaps(
        img,
        np.array([[True, False, True, True]]),
        np.array([[False, False, True, False]]),
    ).tolist() == [[True, False, False, False]]
    refs = {role: np.full((2, 2, 4), 255, "uint8") for role in ANGLES}
    assert unsupported_prior(refs)
    refs["front"][0, 0, :3] = FALLBACK + 20
    assert not unsupported_prior(refs)
    refs.pop("front")
    assert not unsupported_prior(refs)


def test_experimental_variant_requires_clear_gain_and_multiple_views():
    from private_studio.paint_package import opening_trial

    stats = dict(
        extra_filled=2500,
        gaps=100000,
        openings=dict(left=10, right=20),
        scores=dict(
            openings=[[15, 0.15, 0.9]] * 8,
            original=[[23, 0.1, 0.95]] * 8,
            anchored=[[17, 0.13, 1]] * 8,
        ),
    )
    assert opening_trial(stats, "anchored")
    stats["openings"]["left"] = 0
    assert not opening_trial(stats, "anchored")
    stats["openings"]["left"] = 20
    stats["scores"]["openings"] = [[16.1, 0.1, 1]] * 8
    assert not opening_trial(stats, "anchored")
    stats["scores"]["openings"] = [[10, 0.1, 1]] * 7
    assert not opening_trial(stats, "anchored")
