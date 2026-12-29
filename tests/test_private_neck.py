import numpy as np
import pytest
import trimesh
from PIL import Image
from private_studio.neck import neck
from private_studio import multiview
from private_studio.trailing import rejoin


def fixture():
    # A torso with long horizontal arms, a neck, then a wider head.
    def box(width, y0, y1):
        return trimesh.creation.box((width, y1 - y0, 0.12)).apply_translation(
            [0, (y0 + y1) / 2, 0]
        )

    mesh = trimesh.util.concatenate(
        [
            box(0.23, 0, 0.74),
            box(1, 0.74, 0.81),
            box(0.08, 0.81, 0.87),
            box(0.16, 0.87, 1),
        ]
    )
    head = dict(label="a head", score=0.8, box=[216, 0, 296, 80])
    legs = [dict(label="leg", score=0.7, box=[x, 270, x + 35, 500]) for x in [202, 275]]
    views = {"front": [head, *legs], "left": [head], "back": [head]}
    return mesh, views, Image.new("RGBA", (512, 512), "white")


def test_t_pose_without_hat():
    mesh, views, image = fixture()
    decision = neck(mesh, views, image)
    assert decision["kind"] == "head" and 0.81 < decision["level"] < 0.87
    assert np.isclose(decision["center_x"], 0)
    assert neck(trimesh.creation.box([1, 1, 0.2]), views, image) is None


def test_no_duplicate_leg_or_unconfirmed_head():
    mesh, views, image = fixture()
    views["front"][2] = views["front"][1]
    assert neck(mesh, views, image) is None
    mesh, views, image = fixture()
    del views["left"]
    assert neck(mesh, views, image) is None


def test_no_recovery_for_static_or_accepted(monkeypatch, tmp_path):
    for animated, accepted in [(False, False), (True, True)]:
        data = dict(
            settings=dict(animated_parts=animated), motion=dict(accepted=accepted)
        )
        monkeypatch.setattr(multiview, "read_verified_export", lambda folder: data)
        assert not multiview.recover(tmp_path)


def with_tip(z):
    torso, views, image = fixture()
    tip = trimesh.creation.box([0.035, 0.15, 0.034]).apply_translation([0, 0.875, z])
    tie = trimesh.creation.box([0.04, 0.03, abs(z)]).apply_translation([0, 0.93, z / 2])
    mesh = trimesh.boolean.union([*torso.split(), tip, tie], engine="manifold")
    mesh.visual = trimesh.visual.TextureVisuals(uv=np.zeros((len(mesh.vertices), 2)))
    return mesh, views, image


def test_hanging_tip_stays_with_head():
    mesh, views, image = with_tip(-0.12)
    assert neck(mesh, views, image) is None
    plan = neck(mesh, views, image, trailing=True)
    body, parts, _ = rejoin(mesh, plan)
    head, pivot, *_ = parts["Head"]
    assert len(head.decompose()) == len(body.decompose()) == 1
    assert head.bounding_box()[1] < pivot[1]
    assert np.isclose(body.volume() + head.volume(), mesh.volume)
    assert abs(pivot[2]) < 1e-5


def test_front_accessory_is_not_a_rear_strand():
    mesh, views, image = with_tip(0.12)
    assert neck(mesh, views, image, trailing=True) is None
    with pytest.raises(ValueError, match="Unexpected neck fragment"):
        rejoin(mesh, dict(kind="head", level=0.84, center_x=0.0, neck_z=0.0))
