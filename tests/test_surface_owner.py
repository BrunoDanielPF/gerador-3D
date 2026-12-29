import numpy as np
import pytest
import trimesh
from private_studio.surface_owner import transport


def run(parts, holes=(False, False, True, True, True, False)):
    mesh = trimesh.Trimesh(
        [
            [0, 0, 0],
            [1, 0, 0],
            [1, 1, 0],
            [0, 0, 0],
            [1, 1, 0],
            [0, 1, 0],
            [4, 0, 0],
            [5, 0, 0],
            [5, 1, 0],
        ],
        [[0, 1, 2], [3, 4, 5], [6, 7, 8]],
        process=False,
    )
    mesh.vertex_attributes["_PART_ID"] = np.array(parts)
    ids = np.array([0, 0, 0, 1, 2, 1])
    points = np.array(
        [
            [0.1, 0, 0],
            [1, 0.9, 0],
            [0.98, 0.85, 0],
            [0, 0.1, 0],
            [4, 0, 0],
            [0.1, 0.3, 0],
        ]
    )
    colors = np.array([[255, 0, 0], [0, 0, 255]] + [[165, 107, 56]] * 4)
    return transport(
        mesh,
        ids,
        points,
        colors,
        np.array([True, True, False, False, False, False]),
        np.array(holes),
    )


def test_preserves_sharp_paint_crosses_uv_cut_and_ignores_disconnected_or_protected():
    rgb, changed = run([1] * 9)
    assert changed.tolist() == [False, False, True, True, False, False]
    assert rgb.tolist() == [
        [255, 0, 0],
        [0, 0, 255],
        [0, 0, 255],
        [255, 0, 0],
        [165, 107, 56],
        [165, 107, 56],
    ]


def test_no_cross_part_transfer():
    _, changed = run([1] * 3 + [2] * 6)
    assert changed.tolist() == [False, False, True, False, False, False]


def test_rejects_mixed_labels_and_overlapping_masks():
    with pytest.raises(ValueError, match="part"):
        run([1] + [2] * 8)
    with pytest.raises(ValueError, match="mask"):
        run([1] * 9, [True] * 6)
