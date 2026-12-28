import numpy as np
import pytest
import trimesh
from scripts.beta_paint_trial import extend, select_repair


def test_no_cross_part_propagation():
    mesh = trimesh.Trimesh(
        vertices=[
            [0, 0, 0],
            [0.01, 0, 0],
            [0, 0.01, 0],
            [0.01, 0, 0],
            [0.01, 0.01, 0],
            [0, 0.01, 0],
            [1, 1, 1],
        ],
        faces=[[0, 1, 2], [3, 4, 5]],
        process=False,
    )
    rgb = np.array([[0.0, 1.0, 2.0], [165, 107, 56]])
    ids = np.array([0, 1])
    seen = np.array([True, False])
    changed, fill = extend(mesh, ids, rgb, seen, limit=1.0)
    assert fill.tolist() == [False, True]
    np.testing.assert_array_equal(changed[1], rgb[0])
    mesh.vertex_attributes["_PART_ID"] = np.array([1, 1, 1, 2, 2, 2, 3])
    changed, fill = extend(mesh, ids, rgb, seen, limit=1.0)
    np.testing.assert_array_equal(changed, rgb)
    assert not fill.any()


@pytest.mark.parametrize(
    "feature,value", [(0, 1.051), (1, 0.207), (2, 0.989), (2, 1.011)]
)
def test_reject_one_bad_angle(feature, value):
    base = np.tile([1.0, 0.2, 1.0], (8, 1))
    test = base.copy()
    test[:, 0] -= 0.2
    assert select_repair(dict(original=base, test=test)) == "test"
    test[7, feature] = value
    assert select_repair(dict(original=base, test=test)) == "original"


def test_incomplete_rejected():
    base = np.tile([1.0, 0.2, 1.0], (8, 1))
    with pytest.raises(ValueError):
        select_repair(dict(original=base, test=base[:7]))
    base[2, 2] = np.nan
    with pytest.raises(ValueError):
        select_repair(dict(original=base))
