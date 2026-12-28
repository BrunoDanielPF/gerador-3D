import numpy as np
import pytest
from private_studio.tread import ring, recolor, separate


def test_lower_annulus_excludes_hub_and_arch():
    y, x = np.indices((120, 120))
    r = np.hypot(y - 60, x - 60)
    image = np.full((120, 120, 4), 255, dtype="uint8")
    image[(r > 26) & (r < 38) & (y > 60), :3] = [60, 34, 24]
    assert ring(image, (60, 60, 40, 40)).tolist() == [60, 34, 24]
    image[:, :, 3] = 0
    assert ring(image, (60, 60, 40, 40)) is None


def test_ambiguous_or_bright_tires_do_not_trigger_black_paint():
    img = np.full((120, 120, 4), 255, dtype="uint8")
    assert ring(img, (60, 60, 40, 40)) is None
    img[::2, :, :3] = 0
    assert ring(img, (60, 60, 40, 40)) is None


def test_repair_only_bright_material_in_tread():
    img = np.array([[[220, 128, 80], [32, 30, 27], [183, 92, 47]]], dtype="uint8")
    before = img.copy()
    new, changes = recolor(img, np.array([[True, True, False]]), np.array([30, 30, 30]))
    np.testing.assert_array_equal(img, before)
    assert changes.tolist() == [[True, False, False]]
    assert new.tolist() == [[[30, 30, 30], [32, 30, 27], [183, 92, 47]]]


def test_prevent_overwrite(tmp_path):
    with pytest.raises(ValueError, match="copy"):
        separate(tmp_path / "file.glb", tmp_path / "file.glb", np.zeros(3))
