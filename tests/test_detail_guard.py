import numpy as np
import pytest
from private_studio.detail_guard import variants, trial, eligible


def test_fine_strokes_protected_and_gaps_filled():
    old = np.full((70, 80, 3), 190, np.uint8)
    old[10:30, 10:30:2] = 0
    new = np.full_like(old, 120)
    diag = np.tile(np.array([38, 165, 89], dtype=np.uint8), (70, 80, 1))
    old[15, 15] = [165, 107, 56]
    diag[15, 15] = [56, 63, 76]
    diag[-1, -1] = 0
    result, stats = variants(old, new, diag)
    assert stats["strokes"] > 0
    protected = np.asarray(result["detail"])
    assert (protected[14, 14] == 0).all()
    assert (protected[15, 15] == 120).all()
    assert (protected[60, 60] == 120).all()
    assert (protected[-1, -1] == 190).all()
    assert (np.asarray(result["gaps"])[60, 60] == 190).all()
    with pytest.raises(ValueError):
        variants(old, new[:-1], diag)


def test_reject_one_bad_angle():
    metrics = dict(
        original=np.tile([50, 0.4, 1], (8, 1)), detail=np.tile([40, 0.35, 1], (8, 1))
    )
    assert trial(metrics)
    metrics["detail"][7, 1] = 0.41
    assert not trial(metrics)
    metrics["detail"][7, 1] = np.nan
    assert not trial(metrics)
    assert not eligible({})
    assert eligible(
        {"motion": {"accepted": True, "levels": [{"proposal": {"kind": "wheels"}}] * 3}}
    )
    assert not eligible(
        {"motion": {"accepted": True, "levels": [{"proposal": {"kind": "head"}}] * 3}}
    )
