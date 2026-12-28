import numpy as np
import pytest
from PIL import Image
from app.regional_projection import preserve_regions
from app.regional_projection import align, grid, winner, semantic_regions, adaptive_gain


def test_restore_only_vetoed_region_and_keep_uv_orientation():
    base = Image.new("RGB", (64, 64), (10, 10, 10))
    other = Image.new("RGB", (64, 64), (30, 30, 30))
    footprints = [np.array([[0.25, 0.25]]), np.array([[0.25, 0.75]])]
    safe = np.zeros((2, 2))
    assert preserve_regions(base, other, footprints, safe) is None
    safe[0, 1] = 0.6
    out = np.asarray(preserve_regions(base, other, footprints, safe))
    assert out[47, 16, 0] == 10
    assert out[15, 16, 0] == 30
    assert 10 < out[47, 21, 0] < 30


def test_wheels_require_two_spaced_pairs_and_preserve_raw_observations():
    def wheels(size):
        return [
            dict(label="a car wheel", score=0.8, box=[x, 300, x + size, 300 + size])
            for x in (100, 300)
        ]

    obs = {"views": {"left": wheels(60), "right": wheels(60)}}
    assert semantic_regions(obs)["wheel_support"]
    for other in (wheels(14), wheels(60)[:1], wheels(60)[:1] * 2, []):
        obs["views"]["right"] = other
        filtered = semantic_regions(obs)
        assert not filtered["views"]["left"]
        assert len(obs["views"]["left"]) == 2


def test_local_contrast_damps_excess_and_recovers_weak_edges():
    image = np.zeros((64, 64, 3), dtype="f")
    image[:, 32:] = 200
    assert adaptive_gain(image, image / 4)[32, 32] < 0
    assert adaptive_gain(image / 4, image)[32, 32] > 0.5


def test_local_face_regression_blocks_global_gain():
    base = np.tile([40, 0.3, 0.9], (8, 1))
    values = dict(original=base, good=base + [-1, -0.01, 0.02])
    face = dict(original=[[20, 4], [30, 6]], good=[[12, 3], [30, 7]])
    assert winner(values, face) == "original"
    face["good"][1][1] = 5
    assert winner(values, face) == "good"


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
    assert not Reconstruction(**params, head_details=True).adaptive_paint
    assert Reconstruction(
        **params, head_details=True, adaptive_paint=True
    ).adaptive_paint
    with pytest.raises(ValueError):
        Reconstruction(asset_id="test", adaptive_paint=True)
    with pytest.raises(ValueError):
        Reconstruction(**params, head_details=True, normal_maps=True)
