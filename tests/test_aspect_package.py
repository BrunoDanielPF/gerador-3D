import json
import pytest
import numpy as np
from app.reference_sheet import REFERENCE_ROLES
from private_studio.aspect_package import scene
from private_studio.aspect_review import verdict


@pytest.mark.parametrize(
    "row,expected",
    [
        ([0.81, 18, 4], None),
        ([0.799, 18, 4], "shape"),
        ([0.81, 20.01, 4], "paint"),
        ([0.81, 18, 5.01], "paint"),
        ([0.81, 18, float("nan")], "coverage"),
        ([0.81, 18], "coverage"),
        (None, "coverage"),
    ],
)
def test_no_loss_hidden_by_average(row, expected):
    before = {r: [0.8, 20, 5] for r in REFERENCE_ROLES}
    after = {r: [0.81, 18, 4] for r in before}
    after["back_right"] = row
    assert verdict(before, after) == expected
    del after["front"]
    assert verdict(before, after) == "coverage"


def test_no_marginal_change():
    def scores(iou, rgb):
        return {r: [iou, rgb, 5] for r in REFERENCE_ROLES}

    assert verdict(scores(0.8, 20), scores(0.804, 18)) == "shape"
    assert verdict(scores(0.8, 20), scores(0.81, 19.1)) == "paint"


def test_collision_rescales_only_above_axle_and_preserves_radius(tmp_path):
    src, dest = tmp_path / "before", tmp_path / "after"
    shapes = dict(
        Body=[dict(center=[0, 1, 0], size=[2, 2, 2])],
        WheelRearLeft=[dict(center=[0, 0, 0], height=0.25, radius=0.4)],
    )

    def convert():
        src.write_text("configuration = " + json.dumps(dict(shapes=shapes)))
        scene(src, dest, dict(scale=[0.8, 1.2], roof=1))

    convert()
    out = json.loads(dest.read_text().split(" = ")[1])["shapes"]
    np.testing.assert_allclose(out["Body"][0]["size"], [1.6, 2.2, 2])
    np.testing.assert_allclose(out["Body"][0]["center"], [0, 1.1, 0])
    assert out["WheelRearLeft"][0] == dict(center=[0, 0, 0], height=0.2, radius=0.4)
    shapes["Passenger"] = shapes["Body"]
    with pytest.raises(ValueError):
        convert()
