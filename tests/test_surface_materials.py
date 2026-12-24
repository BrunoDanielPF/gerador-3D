import numpy as np
from types import SimpleNamespace
from app.surface_materials import protect_edges, restore_eye, features, paint, box, loss


def test_unknown_subject_untouched():
    assert features(None, {}) is None
    assert not paint(None, None, None)["applied"]
    assert box([dict(label="eye", box=[-12, 0, 2, 4], score=0.89)], "eye") is None


def test_uv_cut_guard():
    obj = SimpleNamespace(
        edges_sorted=np.array([[0, 1], [1, 2], [1, 2]]),
        visual=SimpleNamespace(uv=np.array([[0.1, 0.25], [0.9, 0.25], [0.5, 0.8]])),
    )
    protected = protect_edges(obj, 64)
    assert protected[15:17, 7:57].all()
    assert not protected[35:, 25:35].any()


def test_faded_ink_requires_local_and_opposite_support():
    row = np.column_stack([np.ones(9), np.arange(9) * 0.002, np.zeros(9)])
    xyz = np.vstack([row, row * [-1, 1, 1]])
    colors = np.full((18, 3), 45.0)
    colors[4] = 97
    result = restore_eye(xyz, colors, 0, 1)
    np.testing.assert_array_equal(result[4], 87)
    np.testing.assert_array_equal(result[9:], colors[9:])
    colors[13] = 97
    np.testing.assert_array_equal(restore_eye(xyz, colors, 0, 1), colors)
    colors[:9] = 97
    colors[9:] = 45
    np.testing.assert_array_equal(restore_eye(xyz, colors, 0, 1), colors)


def test_palette_error_is_not_spatial():
    c = np.arange(30).reshape(10, 3)
    assert loss(c, c[::-1]) == 0
    assert np.isclose(loss(c, c + 10), 10)
