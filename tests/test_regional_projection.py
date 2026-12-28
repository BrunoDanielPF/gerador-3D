import numpy as np
import pytest
from app.regional_projection import align, grid, winner
from app.models3d import Reconstruction


def test_local_match_retains_unrelated_texture():
    ref = np.zeros((80, 80, 4), np.float32)
    ref[:, :, 3] = 255
    ref[34:41, 33:38, :3] = 200
    ref[31:34, 39:42, :3] = 120
    color = np.roll(ref[:, :, :3], (2, -2), axis=(0, 1))
    target, shifts = align(color, ref, [("eye", (25, 25, 50, 50))])
    assert shifts[0][:3] == ["eye", -2, 2]
    np.testing.assert_array_equal(target[:, :, :3], color)
    assert not align(color, ref, [("other", (1, 1, 6, 6))])[1]


def test_incomplete_or_invalid_comparison_keeps_original():
    base = np.tile([40, 0.3, 0.9], (8, 1))
    safe = base + [-1, -0.01, 0.02]
    assert winner({"original": base, "candidate": safe[:1]}) == "original"
    assert winner({"original": base[:7], "candidate": safe[:7]}) == "original"
    base[0, 0] = np.nan
    assert winner({"original": base, "candidate": safe}) == "original"


def test_empty_foreground_is_not_projected():
    with pytest.raises(ValueError):
        grid(np.zeros((30, 30), bool))


@pytest.mark.parametrize(
    "column,amount", [(0, 0.5), (1, 0.01), (2, -0.02), (2, 0.2), (0, np.nan)]
)
def test_veto_even_when_average_improves(column, amount):
    base = np.tile([40, 0.3, 0.9], (8, 1))
    safe = base + [-1, -0.01, 0.02]
    broken = base + [-4, -0.04, 0.04]
    broken[4, column] = base[4, column] + amount
    assert winner(dict(original=base, bad=broken)) == "original"
    assert winner(dict(original=base, bad=broken, good=safe)) == "good"


def test_requires_verified_game_inputs():
    params = dict(
        asset_id="test",
        engine="hunyuan-mv",
        export_mode="game",
        regional_projection=True,
    )
    with pytest.raises(ValueError):
        Reconstruction(**params)
    assert Reconstruction(**params, head_details=True).regional_projection
    with pytest.raises(ValueError):
        Reconstruction(**params, head_details=True, normal_maps=True)
