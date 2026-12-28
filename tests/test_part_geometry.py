import numpy as np
import pytest
import trimesh
from app.models3d import Reconstruction
from app.part_geometry import candidate, fit, cross_products


def test_missing_features_never_mutates_geometry():
    mesh = trimesh.creation.box()
    before = mesh.vertices.copy()
    assert not fit(mesh, None)["applied"]
    np.testing.assert_array_equal(before, mesh.vertices)


def test_local_step_rejects_inversion_and_stretch():
    vertices = np.array([[0.0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 1, 0]])
    faces = np.array([[0, 1, 2]])
    normals = cross_products(vertices, faces)
    args = vertices, faces, normals, np.array([0, 0, 1, 1]), (0, 1, 0)
    assert candidate(*args, -2) is None
    assert candidate(*args, 1) is None
    moved = candidate(*args, 0.1)
    np.testing.assert_array_equal(moved[2], moved[3])
    np.testing.assert_array_equal(moved[:2], vertices[:2])


def test_geometry_needs_head_evidence_but_not_paint():
    params = dict(
        asset_id="test", engine="hunyuan-mv", export_mode="game", part_geometry=True
    )
    with pytest.raises(ValueError):
        Reconstruction(**params)
    assert not Reconstruction(**params, head_details=True).adaptive_paint
