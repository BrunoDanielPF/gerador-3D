import numpy as np
from PIL import Image
from app.part_finish import segment, regional_color, relief


def test_conflicting_owners_and_hidden_palette_are_immutable():
    pixels = Image.new("RGB", (32, 40), (100, 100, 100))
    uv = np.array([[0.2, 0.2], [0.2, 0.2], [0.4, 0.2], [0.5, 0.95]])
    result = regional_color(
        pixels, [(uv, np.array([1, 2, 1, 1]), np.full((4, 3), 120))], 32
    )
    array = np.asarray(result)[::-1]
    assert (array[8, 6] == 100).all()
    assert (array[8, 12] == 104).all()
    assert (array[32:] == 100).all()


def test_no_dark_stroke_no_relief():
    positions = np.ones((40, 40, 4), "f")
    positions[:, :, 0] = np.arange(40)
    image = np.full((40, 40, 4), 255, "uint8")
    mask = np.ones((40, 40), bool)
    assert relief(mask, image, positions) is None
    image[12:15, 10:32, :3] = 0
    assert relief(mask, image, positions).is_volume
    mask[:] = False
    assert relief(mask, image, positions) is None


def test_segmentation_respects_silhouette_and_visible_labels():
    image = np.full((50, 50, 4), 255, "uint8")
    image[:5, :, 3] = 0
    owners = np.ones((50, 50), "uint8")
    owners[:, 25:] = 2
    mask = image[:, :, 3] > 0
    labels, _ = segment(image, owners, mask)
    assert not labels[~mask].any()
    assert labels[20, 12] == 1 and labels[20, 37] == 2
