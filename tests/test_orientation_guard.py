import numpy as np
import pytest
from private_studio.orientation import ANGLES, canonical, decide
from private_studio.multiview import heading_check


def masks():
    result = {}
    for i, role in enumerate(ANGLES):
        frame = np.zeros((64, 64), bool)
        frame[10:50, 3 + 5 * i : 20 + 5 * i] = True
        result[role] = frame
    return result


def test_reversed_and_uncertain():
    ref = masks()
    roles = list(ref)
    flipped = {k: ref[roles[(i + 4) % 8]] for i, k in enumerate(roles)}
    assert decide(ref, flipped)["suggested_degrees"] == 180
    assert decide(ref, ref)["suggested_degrees"] == 0
    flipped["left"] = ref["left"]
    assert decide(ref, flipped)["suggested_degrees"] == 0
    same = dict.fromkeys(ref, ref["front"])
    assert decide(same, same)["suggested_degrees"] == 0
    with pytest.raises(ValueError):
        decide(ref, {})
    with pytest.raises(ValueError):
        canonical(np.zeros((20, 20), bool))


def test_advisory_volume(tmp_path, monkeypatch):
    (tmp_path / "references").mkdir()
    (tmp_path / "process").mkdir()
    monkeypatch.setattr("app.asset_attributes.load_paint_mesh", lambda p: None)
    monkeypatch.setattr(
        "private_studio.heading.inspect", lambda *args: dict(suspect=False)
    )
    assert heading_check(tmp_path)["state"] == "clear"
    (tmp_path / "process/volume.glb").touch()
    monkeypatch.setattr("trimesh.load", lambda *a, **k: None)
    monkeypatch.setattr(
        "private_studio.orientation.inspect", lambda *args: dict(suggested_degrees=180)
    )
    assert heading_check(tmp_path)["state"] == "review"
    monkeypatch.setattr(
        "private_studio.heading.inspect", lambda *args: dict(suspect=True)
    )
    monkeypatch.setattr(
        "private_studio.orientation.inspect",
        lambda *args: pytest.fail("Existing warning must be retained"),
    )
    assert heading_check(tmp_path)["state"] == "review"


def test_consensus_without_strong_profile_and_invalid_evidence():
    from private_studio.orientation import decision

    scores = np.full((2, 8), 0.7)
    scores[1, :6] = 0.76
    report = decision(scores)
    assert report["consensus"] and not report["paired"]
    assert report["suggested_degrees"] == 180
    scores[1, -1] = 0.6
    assert decision(scores)["suggested_degrees"] == 0
    scores[1, 0] = np.nan
    with pytest.raises(ValueError):
        decision(scores)
