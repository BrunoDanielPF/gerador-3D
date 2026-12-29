import numpy as np
import pytest
from private_studio.surface_filter import smooth
from scripts.beta_edge_audit import measure


def test_local_filter():
    xyz = np.zeros((32, 3))
    n = np.tile([0.0, 0.0, 1.0], (32, 1))
    parts = np.zeros(32)
    rgb = np.full((32, 3), 100, np.uint8)
    rgb[0] = 120
    parts[8:16] = 1
    n[16:24] *= -1
    rgb[8:24] = 150
    rgb[24:] = 240
    allowed = np.arange(32) == 0
    out = smooth(xyz, n, parts, rgb, allowed, 1)
    assert (out[0] == 102).all()
    assert np.array_equal(out[1:], rgb[1:])
    assert (rgb[0] == 120).all()


def test_distinguish_false_and_missing():
    ref = np.full((64, 64, 4), 255, np.uint8)
    src = ref.copy()
    ref[10:25, 10:25, :3] = 0
    src[36:56, 36:56, :3] = 0
    result = measure(ref, src, ref)
    assert result["original"][3] > 0 and result["original"][4] > 0
    assert result["anchored"][3:] == [0, 0]
    src[0, 0, 3] = 0
    with pytest.raises(ValueError, match="Silhouette"):
        measure(ref, src, ref)
