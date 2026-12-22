import numpy as np
import pytest
import trimesh

from app.collapsed_faces import closed_reduction_source


def test_recovery_keeps_original_and_all_valid_faces():
    mesh = trimesh.creation.box()
    original = mesh.faces.copy()
    mesh.faces = np.vstack([original, [0, 0, 1], [2, 3, 2]])
    before = mesh.faces.copy()
    cleaned, count = closed_reduction_source(mesh)
    assert count == 2 and cleaned.is_watertight
    np.testing.assert_array_equal(mesh.faces, before)
    np.testing.assert_array_equal(cleaned.faces, original)
    np.testing.assert_array_equal(cleaned.vertices, mesh.vertices)


def test_small_triangles_are_preserved():
    mesh = trimesh.creation.box(extents=[1e-6] * 3)
    cleaned, count = closed_reduction_source(mesh)
    assert cleaned is mesh and count == 0


def test_hole_is_not_repaired():
    mesh = trimesh.creation.box()
    mesh.faces = np.vstack([mesh.faces[1:], [1, 1, 2]])
    with pytest.raises(ValueError, match='aberta'):
        closed_reduction_source(mesh)
