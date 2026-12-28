import numpy as np
import trimesh
from PIL import Image
from private_studio.neck import neck
from private_studio import multiview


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
