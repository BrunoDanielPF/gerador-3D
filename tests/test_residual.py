from types import SimpleNamespace
import numpy as np
import pytest
from private_studio.residual import repair, consensus
from private_studio.paint import FALLBACK


def test_consensus_protects_text_and_color():
    rgb = np.tile([25, 52, 90], (4, 12, 1))
    rgb[1, :4] = 230
    rgb[2] = FALLBACK
    test = np.array([(FALLBACK + rgb[0, 0]) / 2, FALLBACK, FALLBACK, [155, 140, 55]])
    _, mask = consensus(rgb, test, FALLBACK)
    assert mask.tolist() == [True, False, False, False]


def test_cross_surface_checks():
    parts = np.array([0, 0, 0, 1, 1, 1])
    mesh = SimpleNamespace(
        vertex_attributes={"_PART_ID": parts},
        vertices=np.zeros((6, 3)),
        faces=np.arange(6).reshape(2, 3),
        extents=np.ones(3),
    )
    pos = np.zeros((18, 3))
    pos[13, 1] = 0.1
    normals = np.tile([0.0, 1.0, 0.0], (18, 1))
    normals[14] *= -1
    rgb = np.tile([33, 33, 33], (18, 1))
    rgb[12:] = FALLBACK
    ids = np.zeros(18, int)
    ids[15] = 1
    missing = np.arange(18) >= 12
    missing[16:] = False
    observed = np.arange(18) < 12
    observed[17] = True
    args = (mesh, ids, pos, normals, rgb, missing, observed, FALLBACK)
    out, changed = repair(*args)
    assert np.flatnonzero(changed).tolist() == [12]
    np.testing.assert_array_equal(out[12], rgb[0])
    np.testing.assert_array_equal(out[~changed], rgb[~changed])
    parts[0] = 1
    with pytest.raises(ValueError, match="Mixed material"):
        repair(*args)


def test_palette_guard():
    from private_studio.residual import palette_guard
    from private_studio.paint import ANGLES

    raw = np.tile(FALLBACK, (1, 4, 1)).astype("uint8")
    before = raw.copy()
    before[0, 2] = 35
    raw[0, 3] = 35
    candidate = np.full_like(raw, 35)
    candidate[0, 1] = 125
    refs = {role: np.tile(np.uint8([35, 35, 35, 255]), (12, 12, 1)) for role in ANGLES}
    first = next(iter(refs.values()))
    first[0, 0, :3] = 125
    result = palette_guard(raw, before, candidate, refs)
    assert (result[0, 0] == 35).all()
    np.testing.assert_array_equal(result[:, 1:], before[:, 1:])
    first[0, 1, :3] = FALLBACK
    np.testing.assert_array_equal(palette_guard(raw, before, candidate, refs), before)
    with pytest.raises(ValueError, match="Incomplete"):
        palette_guard(raw, before, candidate, {})
