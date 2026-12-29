import numpy as np
import pytest
from private_studio.hidden_color import fill


def test_preserve_observed_and_reject_stroke_donors():
    xyz = np.zeros((42, 3))
    xyz[:40, 0] = np.linspace(0.002, 0.02, 40)
    xyz[40] = [0.0001, 0, 0]
    normals = np.tile([0, 1, 0], (42, 1))
    rgb = np.full((42, 3), 152, np.uint8)
    rgb[40:] = 0
    weight = np.ones(42)
    weight[-1] = 0
    out = fill(xyz, normals, rgb, weight, np.arange(42) < 40, 1)
    assert np.array_equal(out[:-1], rgb[:-1])
    assert (out[-1] == 152).all()
    assert (rgb[-1] == 0).all()


def test_prefer_faces_in_same_direction_and_reject_empty():
    xyz = np.array([[0.0, 0, 0], [0.004, 0, 0], [0.02, 0, 0]])
    normals = np.array([[0, 0, 1], [0, 0, -1], [0, 0, 1]])
    rgb = np.array([[0, 0, 0], [122, 0, 0], [0, 122, 0]], np.uint8)
    w = np.array([0.0, 1.0, 1.0])
    flags = np.ones(3, bool)
    assert np.array_equal(fill(xyz, normals, rgb, w, flags, 1)[0], rgb[2])
    assert np.array_equal(
        fill(xyz, normals, rgb, np.array([0, 1, 0]), flags, 1)[0], rgb[1]
    )
    with pytest.raises(ValueError):
        fill(xyz, normals, rgb, np.zeros(3), flags, 1)
    with pytest.raises(ValueError):
        fill(xyz, normals, rgb, w, flags, 0)


def test_consensus_only_changes_weak_top_with_enough_support():
    from private_studio.hidden_color import consensus

    xyz = np.zeros((104, 3))
    xyz[:100, :2] = np.indices((10, 10)).reshape(2, -1).T * 0.007 - 0.033
    normals = np.tile([0.0, 1.0, 0.0], (104, 1))
    normals[-1] = [1, 0, 0]
    rgb = np.full((104, 3), 175, np.uint8)
    rgb[-4:] = 0
    weight = np.ones(104)
    weight[-4:] = [0.3, 0.8, 0.3, 0.3]
    uniform = np.arange(104) < 100
    uniform[-2] = True
    out, mask = consensus(xyz, normals, rgb, weight, uniform, 1)
    assert np.flatnonzero(mask).tolist() == [100]
    assert (out[100] == 175).all()
    assert np.array_equal(out[~mask], rgb[~mask])
    rgb[:50] = 0
    assert not consensus(xyz, normals, rgb, weight, uniform, 1)[1].any()


def test_uv_padding_and_flip_match_export():
    from private_studio.silhouette import atlas_mask
    from scipy.ndimage import distance_transform_edt

    surface = np.array([[True, False], [False, False], [False, True]])
    margin = distance_transform_edt(
        ~surface, return_indices=True, return_distances=False
    )
    mask = atlas_mask(surface, margin, [True, False])
    assert mask.tolist() == [[False, False], [True, False], [True, True]]


def test_cross_camera_selection_rejects_outlier_and_hidden():
    from private_studio.hidden_color import supported_color

    colors = [np.array([[v, v, v], [v, v, v]], np.uint8) for v in (5, 132, 141, 6)]
    out = supported_color(
        list(
            zip(
                colors,
                [
                    np.array(w)
                    for w in ((0.9, 0.9), (0.8, 0.4), (0.79, 0.0), (0.0, 0.0))
                ],
            )
        )
    )
    assert out[:, 0].tolist() == [132, 5]


def test_dark_filter_requires_a_visible_strong_alternative():
    from private_studio.hidden_color import reject_isolated_dark

    dark = np.full((3, 3), 20, np.uint8)
    light = np.full((3, 3), 120, np.uint8)
    assert reject_isolated_dark(
        [(dark, np.ones(3)), (light, np.array([0.0, 0.4, 0.65]))]
    )[:, 0].tolist() == [20, 20, 120]
    assert (dark == 20).all()
