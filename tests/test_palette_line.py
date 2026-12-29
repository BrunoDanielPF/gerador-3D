import numpy as np
from private_studio.palette_line import clean, infer, ANGLES, FALLBACK


def test_eight_matching_views_and_no_warm_detail_required():
    refs = {
        role: np.full((32, 32, 4), [152, 160, 168, 255], np.uint8) for role in ANGLES
    }
    assert np.array_equal(infer(refs), [152, 160, 168])
    assert infer(dict(list(refs.items())[:-1])) is None
    refs["back"][6, 7, :3] = FALLBACK
    assert infer(refs) is None
    refs["back"][6, 7, :3] = [208, 100, 8]
    assert infer(refs) is None


def test_reject_multicolor_and_restore_only_prior_mixtures():
    refs = {
        role: np.full((32, 32, 4), [152, 160, 168, 255], np.uint8) for role in ANGLES
    }
    refs["front"][:10, :, :3] = [40, 40, 210]
    refs["back"][:10, :, :3] = [40, 230, 210]
    assert infer(refs) is None
    mid = np.array([152, 160, 168], np.float32)
    texture = np.array(
        [[FALLBACK, (mid + FALLBACK) / 2, mid, [242, 128, 82]]], np.uint8
    )
    result, count = clean(texture, mid, np.ones((1, 4), bool))
    assert count == 2
    assert np.all(result[0, :3] == mid)
    assert np.array_equal(result[0, 3], texture[0, 3])
    assert np.array_equal(texture[0, 0], FALLBACK)

    restricted, n = clean(texture, mid, np.array([[False, True, True, True]]))
    assert n == 1 and np.array_equal(restricted[0, 0], texture[0, 0])
