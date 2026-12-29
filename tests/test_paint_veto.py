import numpy as np
import pytest
from private_studio.paint_veto import risks, footprint
from private_studio.paint_package import build_variant


def test_veto_protects_bilinear_taps_and_orientation():
    uv = np.array([[0.25, 0.25], [0.0, 1.0]])
    mask = footprint(uv, 8)
    assert mask[5:7, 1:3].all()
    assert mask[0, 0] and mask.sum() == 5


def test_quality_loss_per_view():
    control = np.tile([10.0, 0.2, 0.8], (8, 1))
    candidate = control.copy()
    candidate[:, 0] -= 1
    candidate[1, 2] = 1.15
    candidate[2, 0] = 11
    candidate[3, 1] = 0.21
    candidate[4, 2] = 0.75
    data = dict(original=control, anchored=candidate)
    assert np.flatnonzero(risks(data)).tolist() == [2, 3, 4]
    candidate[0, 0] = np.nan
    with pytest.raises(ValueError):
        risks(data)
    with pytest.raises(ValueError):
        risks(dict(original=control[:-1], anchored=control))


def test_selective_never_replaces_existing(tmp_path):
    (tmp_path / "selective").mkdir()
    assert not build_variant(tmp_path, selective=True)
    with pytest.raises(ValueError):
        build_variant(tmp_path, selective=True, detail=True)
