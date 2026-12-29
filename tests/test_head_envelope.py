import numpy as np
from private_studio.head_envelope import shoulders, envelope


def figure():
    frame = np.zeros((512, 512, 4), np.uint8)
    frame[50:200, 180:330, 3] = 255
    frame[200:252, 200:310, 3] = 255
    frame[252:316, 64:448, 3] = 255
    frame[316:451, 189:312, 3] = 255
    return frame


def test_prefers_neck_below_hat_over_brim_and_ignores_detached_accessory():
    ref = figure()
    ref[155:177, 110:400, 3] = 255
    ref[110:244, 33:49, 3] = 255
    plan = shoulders(ref)
    assert 252 <= plan["row"] <= 261
    assert 248 < plan["center"] < 260


def test_unknown_for_head_only_or_empty_reference():
    frame = figure()
    frame[50:451, 10:480, 3] = 255
    assert shoulders(frame) is None
    assert shoulders(frame * 0) is None


def test_combines_depth_projection_and_neck_and_abstains_on_bad_depth():
    ref = figure()
    visible = np.ones((512, 512, 4))
    visible[:, :, 1] = 0.5
    points = np.zeros((6, 3))
    points[:, 1] = [1, 0, 0.4, 0.9, 0.9, 0.53]
    coords = np.array(
        [[255, 132], [255, 415], [255, 135], [255, 308], [77, 140], [255, 195]]
    )
    weight = envelope(points, coords, ref, np.eye(4), visible)
    np.testing.assert_array_equal(weight[:5], [1, 0, 0, 0, 0])
    assert 0 < weight[5] < 1
    visible[:, :, 1] = 0.9
    assert envelope(points, coords, ref, np.eye(4), visible) is None
    assert envelope(points, coords, ref, np.eye(4), visible * 0) is None


def test_transfer_checks_silhouette_and_reprojects_center():
    from private_studio.head_envelope import transfer

    ref = figure()
    plan = shoulders(ref)
    moved = np.roll(ref, (3, 11), axis=(0, 1))
    new = transfer(ref, moved)
    assert new["fraction"] == plan["fraction"]
    assert new["center"] == plan["center"] + 11
    assert new["row"] == plan["row"] + 3
    assert transfer(ref, ref * 0) is None
    moved[290:370] = 0
    assert transfer(ref, moved) is None


def test_lower_area_counts_only_visible_edits():
    from scripts.beta_bounded_face import changed_lower

    ref = figure()
    candidate = ref.copy()
    candidate[:200, :, :3] = 120
    candidate[325:330, 200:204, 0] = 4
    candidate[409, 204, 0] = 3
    candidate[400, 4, 0] = 78
    assert changed_lower(ref, candidate) == 20


def test_region_comparison_removes_offset_but_exposes_lower_color_change():
    from scripts.beta_body_face import regional_error
    import pytest

    ref = figure()
    ref[:, :, :3] = 100
    shifted = np.roll(ref, 11, axis=0)
    stained = shifted.copy()
    stained[355:, :, :3] = 10
    metrics = regional_error(ref, [shifted, stained])
    assert metrics["upper"] == [0, 0]
    assert metrics["lower"][0] == 0 and metrics["lower"][1] > 0
    stained[200, 200, 3] = 0
    with pytest.raises(ValueError):
        regional_error(ref, [shifted, stained])


def test_retain_prior_only_on_unobserved_islands():
    from scripts.beta_body_face import preserve
    from PIL import Image
    import pytest

    old = Image.new("RGB", (4, 5), "blue")
    new = Image.new("RGB", (4, 5), "red")
    isolated = Image.new("1", old.size)
    isolated.putpixel((3, 2), 1)
    expected = np.array(new)
    expected[2, 3] = [0, 0, 255]
    np.testing.assert_array_equal(np.asarray(preserve(new, old, isolated)), expected)
    with pytest.raises(ValueError):
        preserve(new, old, isolated.convert("L"))
