from types import SimpleNamespace
import numpy as np
import pytest
from app import paint_guard as guard


def test_local_regression_overrides_better_average():
    base = np.tile([40, 0.2, 0.9], (8, 1))
    candidate = base + [-1, -0.01, 0.02]
    assert guard.compare(base, candidate, [], [])["accepted"]
    candidate[3, 0] = 40.1
    result = guard.compare(base, candidate, [], [])
    assert not result["accepted"] and result["failed_views"] == [3]
    assert not guard.compare(base, base, [[2, 3]], [[2, 4]])["accepted"]
    assert not guard.compare(base, base, [[2, 3]], [])["accepted"]
    assert not guard.compare(base, base[:7], [], [])["accepted"]
    assert not guard.compare(base, base * np.nan, [], [])["accepted"]


@pytest.mark.parametrize("mode", ["better", "worse", "missing"])
def test_combined_fit(monkeypatch, mode):
    mesh = SimpleNamespace(
        vertices=np.zeros((3, 3)),
        visual=SimpleNamespace(material=SimpleNamespace(baseColorTexture=object())),
    )

    def fit(obj, plan):
        obj.vertices += 1
        return {"applied": True}

    def assess(obj, refs, variants, obs, face):
        moved = bool(obj.vertices.any())
        if moved and mode == "missing":
            raise ValueError("empty silhouette")
        face["selected"] = []
        return {
            "selected": np.tile(
                [40 + moved * (1 if mode == "worse" else -1), 0.2, 1], (8, 1)
            )
        }

    monkeypatch.setattr(guard, "fit", fit)
    monkeypatch.setattr(guard, "assess", assess)
    monkeypatch.setattr(guard, "known_cameras", lambda obj: range(8))
    report = guard.guarded_fit(mesh, {}, ({}, {}))
    assert report["applied"] == (mode == "better")
    assert np.all(mesh.vertices == int(mode == "better"))


@pytest.mark.parametrize("success", [True, False])
def test_bounded_retries_always_start_from_original(monkeypatch, success):
    mesh = SimpleNamespace(
        vertices=np.zeros((3, 3)),
        visual=SimpleNamespace(material=SimpleNamespace(baseColorTexture=object())),
    )
    parts = {
        "ear": dict(applied=True, gain=[3], axis=0, scale=0.006),
        "hat": dict(applied=True, gain=[9], axis=1, scale=0.012),
        "unsupported": dict(applied=False),
    }
    attempts = []

    def fit(obj, plan, size=512, steps=None):
        assert not obj.vertices.any()
        attempts.append(steps)
        obj.vertices += len(attempts)
        return dict(applied=True, parts=parts, resolution=size)

    def assess(obj, refs, variants, obs, face):
        index = obj.vertices[0, 0]
        bad = index != 0 and not (success and index == 4)
        face["selected"] = [[10 + int(bad), 2]]
        return {"selected": np.tile([40, 0.2, 1], (8, 1))}

    monkeypatch.setattr(guard, "fit", fit)
    monkeypatch.setattr(guard, "assess", assess)
    monkeypatch.setattr(guard, "known_cameras", lambda obj: range(8))
    result = guard.guarded_fit(mesh, {}, ({}, {}))
    assert result["applied"] is success
    assert len(result["retries"]) == (3 if success else 5)
    assert attempts[1] == {"hat": (1, 0.012)}
    assert attempts[2] == {"ear": (0, 0.006)}
    assert attempts[3] == {"ear": (0, 0.003), "hat": (1, 0.006)}
    assert np.all(mesh.vertices == (4 if success else 0))
    assert result["paint_guard"]["accepted"] is success
