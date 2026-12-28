import numpy as np
from types import SimpleNamespace
from PIL import Image
import pytest
from app import diagonal_views as dv
from app import regional_projection as projection
from app.models3d import Reconstruction


def test_reciprocal_order_requires_both_colour_and_outline():
    a = dict(iou=0.8, rgb=30, cost=0.32)
    b = dict(iou=0.9, rgb=20, cost=0.18)
    assert dv.decision([a, a], [b, b])
    assert not dv.decision([a, a], [a, b])
    assert not dv.decision([a, a], [dict(b, iou=0.7), b])
    assert not dv.decision([a, a], [dict(b, rgb=29), b])


def test_constant_orthographic_scale():
    orbit = dict(target=[0, 0, 0], position=[0, 0, 4], fov=40)
    pts = np.array([[1, 0, 0, 1], [1, 0, 1, 1]])
    for ortho in (True, False):
        clip = pts @ dv.matrix(orbit, 0, 0, ortho).T
        x = clip[:, 0] / clip[:, 3]
        assert bool(np.isclose(x[0], x[1])) == ortho
        assert clip[1, 2] / clip[1, 3] < clip[0, 2] / clip[0, 3]


@pytest.mark.parametrize(
    "case", ["safe", "nominal", "fitted", "order", "missing", "face"]
)
def test_candidate_must_pass_both_orbits(monkeypatch, case):
    base = Image.new("RGB", (8, 8))
    trial = Image.new("RGB", (8, 8), "red")
    material = SimpleNamespace(baseColorTexture=base)
    mesh = SimpleNamespace(visual=SimpleNamespace(material=material))
    report = {
        "front": dict(views={"front_left": {}}, review_order=case == "order"),
        "back": dict(views={"back_right": {}}),
    }
    if case == "missing":
        report["back"] = {"reason": "empty view"}
    monkeypatch.setattr(dv, "calibrated", lambda *a: ({"a": 1}, ["front_left"]))
    monkeypatch.setattr(projection, "propose", lambda *a, **kw: ({}, {"trial": trial}))

    def assess(obj, refs, variants, obs, face, cameras=None):
        before = np.tile([30.0, 0.5, 0.9], (8, 1))
        after = before.copy()
        after[:, 0] -= 0.6
        if case == ("fitted" if cameras else "nominal"):
            after[3, 1] += 0.02
        face.update(original=[[10, 3]], trial=[[11 if case == "face" else 10, 3]])
        return dict(original=before, trial=after)

    monkeypatch.setattr(projection, "assess", assess)
    result = dv.refine(mesh, {}, dict(views={}), report)
    assert result["applied"] is (case == "safe")
    assert material.baseColorTexture is (trial if case == "safe" else base)


def test_requires_opt_in_and_regional_inputs():
    args = dict(
        asset_id="x", engine="hunyuan-mv", export_mode="game", head_details=True
    )
    assert not Reconstruction(**args).diagonal_views
    with pytest.raises(ValueError):
        Reconstruction(**args, diagonal_views=True)
    assert Reconstruction(
        **args, diagonal_views=True, regional_projection=True
    ).diagonal_views
