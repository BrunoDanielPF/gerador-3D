import numpy as np
import pytest
from app.models3d import Reconstruction
from app.passenger import head_box, rig_from_boxes, weights


def test_upper_head_not_vehicle_face():
    hood = dict(label="a head", score=0.95, box=[120, 240, 389, 410])
    passenger = dict(label="a head", score=0.6, box=[155, 70, 350, 177])
    bounds = [50, 50, 450, 450]
    with pytest.raises(ValueError):
        head_box([hood], bounds)
    np.testing.assert_allclose(
        head_box([hood, passenger], bounds), [[0.2625, 0.05], [0.75, 0.3175]]
    )


def test_passenger_shared_pivot_and_smooth_transition():
    bounds = np.array([[-0.7, 0, -1], [0.7, 2, 1]])
    boxes = np.array(
        [
            [[0.25, 0.03], [0.75, 0.3]],
            [[0.25, 0.03], [0.6, 0.31]],
            [[0.4, 0.03], [0.75, 0.3]],
        ]
    )
    rig = rig_from_boxes(bounds, boxes)
    np.testing.assert_allclose(rig["bones"]["Passenger"]["pivot"], [0, 1.4, 0.15])
    ids, mass = weights(
        np.array([[0, 1, 0.15], [0, 1.4, 0.15], [0, 1.65, 0.15], [0, 1.65, -0.85]]),
        rig,
        ["Body", "Wheel", "Passenger"],
    )
    np.testing.assert_allclose(mass.sum(1), 1)
    amount = np.sum((ids == 2) * mass, axis=1)
    assert amount[0] == amount[3] == 0 and amount[2] == 1 and 0 < amount[1] < 1
    boxes[2, :, 0] -= 0.25
    with pytest.raises(ValueError):
        rig_from_boxes(bounds, boxes)


def test_requires_animation():
    opts = dict(engine="hunyuan-mv", asset_id="x", export_mode="game")
    assert not Reconstruction(**opts).passenger_motion
    with pytest.raises(ValueError):
        Reconstruction(**opts, passenger_motion=True)
    assert Reconstruction(
        **opts, passenger_motion=True, animated_parts=True
    ).passenger_motion


def test_unsupported_last_level_falls_back_to_original_wheels(tmp_path, monkeypatch):
    from app import (
        semantic_generation,
        passenger,
        rig_skin,
        rigid_parts,
        motion_delivery,
    )
    import trimesh

    props = {"kind": "wheels"}
    meta = dict(settings=dict(passenger_motion=True), lods=[dict(file="model.glb")] * 3)
    monkeypatch.setattr(
        rigid_parts, "prepare", lambda *a, **k: dict(accepted=True, parts={})
    )
    monkeypatch.setattr(trimesh, "load", lambda *a, **k: None)
    monkeypatch.setattr(passenger, "locate", lambda *a: {"kind": "passenger"})

    def validate(path, rig):
        if path.parent.name == "2":
            raise ValueError("no neck")
        return {}

    monkeypatch.setattr(passenger, "validate", validate)

    def animate(src, dest, parts, rig):
        assert rig is None
        dest.write_bytes(b"wheel")

    monkeypatch.setattr(rig_skin, "animate", animate)
    monkeypatch.setattr(motion_delivery, "build_proxies", lambda *a: dict(shapes={}))
    result = semantic_generation.deliver(tmp_path, meta, props)
    assert result["accepted"] and not result["passenger"]["applied"]
    assert len(result["levels"]) == 3
    assert "rig" not in props
