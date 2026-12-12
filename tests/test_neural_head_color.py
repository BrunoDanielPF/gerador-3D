import numpy as np
import pytest
import trimesh
from app.neural_head_color import field_coordinates,colored_copy


def test_field_frame_inverts_native_up_conversion():
    raw=np.array([[.2,.3,.4],[-.7,.1,-.2]])
    y_up=trimesh.transform_points(raw,trimesh.transformations.rotation_matrix(-np.pi/2,[1,0,0]))
    np.testing.assert_allclose(field_coordinates(y_up),raw,atol=1e-15)


def test_color_copy_preserves_surface_and_rejects_bad_sampling():
    mesh=trimesh.creation.icosphere(subdivisions=1);vertices=mesh.vertices.copy();faces=mesh.faces.copy()
    result=colored_copy(mesh,np.tile([.1,.3,.7],(len(vertices),1)))
    np.testing.assert_array_equal(result.vertices,vertices);np.testing.assert_array_equal(result.faces,faces)
    np.testing.assert_array_equal(mesh.vertices,vertices)
    with pytest.raises(ValueError):colored_copy(mesh,np.zeros((2,3)))
    with pytest.raises(ValueError):colored_copy(mesh,np.full((len(vertices),3),np.nan))
