import numpy as np
import pytest
import trimesh
from app.projective_bands import ProjectiveBands
from app.head_projection import project_pixels


def fixture():
    mesh = trimesh.creation.icosphere(subdivisions=2)
    matrix = np.array([[1,0,0,0], [0,1,0,0], [0,0,-1,2], [0,0,-1,4]], float)
    return mesh, matrix, ProjectiveBands(matrix, [0,0,4], mesh.bounds)


def test_depth_bands_preserve_projection_topology_and_source():
    mesh, matrix, field = fixture()
    original = mesh.vertices.copy()
    changed, stats = field.deform(mesh, [.35,-.2,.3])
    np.testing.assert_allclose(project_pixels(changed.vertices,matrix), project_pixels(mesh.vertices,matrix), atol=1e-10)
    np.testing.assert_array_equal(mesh.vertices, original)
    np.testing.assert_array_equal(changed.faces, mesh.faces)
    assert stats['ground_band_exact']
    assert stats['quality']['accepted']
    assert np.linalg.norm(changed.vertices-original,axis=1).max() <= mesh.extents.max()*.05+1e-12


def test_proxy_and_full_share_continuous_field():
    mesh, _, field = fixture()
    a, _ = field.move(mesh.vertices, [.3,.1,-.2], .5)
    b, _ = field.move(mesh.vertices[::3], [.3,.1,-.2], .5)
    np.testing.assert_allclose(a[::3], b, atol=1e-14)
    zero, _ = field.move(mesh.vertices, [0,0,0])
    np.testing.assert_array_equal(zero, mesh.vertices)


def test_invalid_fields_are_refused():
    mesh, _, field = fixture()
    for coefficients in ([.36,0,0], [np.nan,0,0], [0,0]):
        with pytest.raises(ValueError):
            field.move(mesh.vertices, coefficients)
    with pytest.raises(ValueError):
        field.move(np.array([[0,0,5]]), [0,0,0])
