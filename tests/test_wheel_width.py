import numpy as np
import pytest
from private_studio.wheel_caps import partition
from private_studio.wheel_width import contact, compress, estimates
from private_studio.tread import inner_wall
from PIL import Image


def test_front_and_back_support_contact_width(tmp_path):
    mask = np.zeros((160, 200), bool)
    mask[30:120, :] = True
    mask[120:150, 20:40] = mask[120:150, 160:180] = True
    assert contact(mask) == pytest.approx(0.1)
    folder = tmp_path / "references"
    folder.mkdir()
    for name in ["front", "back"]:
        Image.fromarray(mask.astype("uint8") * 255).convert("RGBA").save(
            folder / (name + ".png")
        )
    with pytest.raises(ValueError, match="Insufficient"):
        estimates(tmp_path)
    for name in ["front", "back"]:
        if name == "back":
            mask[120:150, 40:50] = mask[120:150, 150:160] = True
        im = Image.new("RGBA", (200, 160))
        im.putalpha(Image.fromarray(mask.astype("uint8") * 255))
        im.save(folder / (name + ".png"))
    with pytest.raises(ValueError, match="disagree"):
        estimates(tmp_path)


@pytest.mark.parametrize("sign", [1, -1])
def test_width_keeps_outer_rim_and_radius(sign):
    xyz = np.array(
        [[0.17, 0.1, 0.2], [0.26, 0.2, 0.3], [0.36, 0.1, 0.4], [0.38, 0.2, 0.5]]
    ) * [sign, 1, 1]
    changed = compress(xyz, 0.1)
    assert np.ptp(changed[:, 0]) == pytest.approx(0.1)
    assert (np.diff(changed[:, 0]) * sign > 0).all()
    np.testing.assert_array_equal(changed[2:], xyz[2:])
    np.testing.assert_array_equal(changed[:, 1:], xyz[:, 1:])
    assert inner_wall(changed[:, 0] * sign, 0.38, 0.1).tolist() == [
        True,
        True,
        False,
        False,
    ]
    with pytest.raises(ValueError):
        compress(xyz, 0.01)


def test_cap_selects_only_isolated_triangles_with_known_swatch():
    uv = np.array([[0.0, 0.0], [1.0, 0.0], [0.0, 1.0]] + [[0.5, 0.5]] * 3)
    tri = np.arange(6).reshape(2, 3)
    exterior, cut = partition(uv, tri, [0.5, 0.5])
    np.testing.assert_array_equal(exterior, tri[:1])
    np.testing.assert_array_equal(cut, tri[1:])
    with pytest.raises(ValueError):
        partition(uv, tri, [0.0, 0.0])
    tri[0, 1] = 3
    with pytest.raises(ValueError):
        partition(uv, tri, [0.5, 0.5])
