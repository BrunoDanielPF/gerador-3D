import numpy as np
import pytest
from private_studio.tire_surface import classify, fixed_band, separate


@pytest.mark.parametrize("side", [-1, 1])
def test_tread_protects_hub_and_shared_edges(side):
    pivot = np.array([side * 2.0, 1.0, 0])
    # Outer band, face center and inner wall.
    vertices = np.array(
        [
            [0.4, 1, 0],
            [0.4, 0, 1],
            [0.4, 0.7, 0.7],
            [0.4, 0.2, 0.2],
            [-0.1, 0.1, 0.1],
            [-0.1, 0.1, 0],
            [-0.1, 0, 0.1],
        ]
    )
    vertices[:, 0] *= side
    selected = classify(
        vertices + pivot, np.array([[0, 1, 2], [0, 1, 3], [4, 5, 6]]), pivot
    )
    assert selected.tolist() == [True, False, True]
    with pytest.raises(ValueError, match="hub"):
        classify(vertices[:3] + pivot, np.array([[0, 1, 2]]), pivot)


def test_only_low_faces_within_one_wheel():
    wheels = [(np.array([x, 1, z]), 1.0) for x in (-2, 2) for z in (-3, 3)]
    xyz = np.array(
        [
            [2, 0.1, 3],
            [2, 0.6, 3],
            [2, 0.1, 3.2],
            [2, 0.8, 3],
            [-2, 0.1, 3],
            [2, 0.1, -3],
            *[[0, 0.75, 0]] * 6,
        ]
    )
    faces = np.array([[0, 1, 2], [0, 1, 3], [0, 1, 4], [0, 1, 5], [0, 1, 6]])
    assert fixed_band(xyz, faces, wheels).tolist() == [True, False, False, False, False]
    with pytest.raises(ValueError):
        fixed_band(xyz, faces, wheels[:3])


def test_invalid_color_or_overwrite(tmp_path):
    src = tmp_path / "input.glb"
    with pytest.raises(ValueError, match="copy"):
        separate(src, src, [25] * 3)
    with pytest.raises(ValueError, match="sample"):
        separate(src, tmp_path / "out.glb", [250, 250, 0])


def test_decision_rejects_single_frame_regression():
    from private_studio.tire_surface import choose

    clean = dict(
        mean=[[0.8, 30, 38], [0.9, 28, 31], [0.9, 27, 28]],
        worst=[0, -0.2, -0.1],
        lost=0,
    )
    assert choose({"fixed": [clean] * 3}) == "fixed"
    for change in (
        dict(worst=[0, 0.01, -0.2]),
        dict(lost=1),
        dict(worst=[0, 0, float("nan")]),
    ):
        assert choose({"fixed": [clean, clean, dict(clean, **change)]}) == "previous"
    assert choose({"fixed": [clean]}) == "previous"
