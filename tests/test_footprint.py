import numpy as np
from PIL import Image
import pytest
from private_studio import footprint


@pytest.fixture
def cameras(monkeypatch):
    size = 32
    refs = {k: np.full((size, size, 4), 255, np.uint8) for k in ("front", "left")}
    for ref in refs.values():
        ref[:, :, :3] = 120

    class Projector:
        def __init__(self, mesh, uv_pass):
            assert uv_pass

        def render(self, role, width, positions):
            assert positions and width == size
            y, x = np.indices((size, size))
            coords = np.ones((size, size, 4), "f")
            coords[:, :, 0] = (x + 0.5) / size
            coords[:, :, 1] = (y + 0.5) / size
            if role == "left":
                coords[:, 16:, 3] = 0
            return coords

        def close(self):
            pass

    monkeypatch.setattr(footprint, "SurfaceRenderer", Projector)
    monkeypatch.setattr(
        footprint, "known_cameras", lambda mesh: {k: (None, k) for k in refs}
    )
    return (
        refs,
        Image.new("RGB", (size, size), (40, 40, 40)),
        Image.new("RGB", (size, size), (200, 200, 200)),
    )


def test_filter_estimates_fraction_and_keeps_unchanged_pixels(cameras):
    refs, a, b = cameras
    b.putpixel((8, 14), a.getpixel((8, 14)))
    filtered, soft = footprint.agreement(None, refs, a, b, 32)
    assert filtered.getpixel((10, 14)) == (120,) * 3
    assert soft.getpixel((10, 14)) == (60,) * 3
    assert filtered.getpixel((8, 14)) == (40,) * 3
    assert filtered.getpixel((0, 0)) == (40,) * 3


def test_disagreement_and_printed_boundary_veto(cameras):
    refs, a, b = cameras
    refs["left"][:, :, :3] = 40
    refs["front"][:, 24:, :3] = 220
    filtered, _ = footprint.agreement(None, refs, a, b, 32)
    assert filtered.getpixel((10, 14)) == (40,) * 3
    assert filtered.getpixel((23, 14)) == (40,) * 3
    assert filtered.getpixel((20, 14)) == (120,) * 3


def test_retry_locks_shared_texels(cameras):
    refs, a, b = cameras
    full, half = footprint.agreement(None, refs, a, b, 32, ["front"])
    assert full.getpixel((10, 14)) == half.getpixel((10, 14)) == (200,) * 3
    assert full.getpixel((21, 14)) == (120,) * 3
    assert half.getpixel((21, 14)) == (160,) * 3


def test_reject_loss_in_one_parallel_view_or_contrast():
    scores = {
        k: np.tile([rgb, 0.2, 1.0], (8, 1))
        for k, rgb in dict(original=12, anchored=11, filtered=10).items()
    }
    assert footprint.accepted(scores)
    scores["filtered"][3, 1] += 0.00001
    assert not footprint.accepted(scores)
    scores["filtered"][3] = [10, 0.2, 0.7]
    assert not footprint.accepted(scores)
