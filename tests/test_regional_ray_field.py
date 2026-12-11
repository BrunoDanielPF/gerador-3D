import numpy as np
import pytest,trimesh
from app.texturing import pose_matrix
from app.head_projection import project_pixels
from app.regional_ray_field import fit_ray_depth,regional_ray_deform


def test_lateral_fit_recovers_depth_without_using_oblique_points():
    eye=np.array([0.,0.,5.]);front=pose_matrix(eye,[0,0,0],(0,1,0),40)
    side=pose_matrix([5,0,0],[0,0,0],(0,1,0),40)
    point=np.array([.1,.2,.3]);target=point+(point-eye)*(.05/float(np.r_[point,1]@front[3]))
    observation=dict(role='left',matrix=side,pixel=project_pixels([target],side)[0])
    result=fit_ray_depth(point,eye,front,[observation],1.)
    assert abs(result['depth_delta']-.05)<1e-5 and result['training_consistent']
    np.testing.assert_allclose(project_pixels([result['point']],front),project_pixels([point],front),atol=1e-10)
    with pytest.raises(ValueError):fit_ray_depth(point,eye,front,[dict(observation,role='front_left')],1.)


def test_regional_field_keeps_exterior_and_projection_exact():
    mesh=trimesh.creation.icosphere(subdivisions=2);original=mesh.vertices.copy()
    eye=np.array([0.,0.,5.]);matrix=pose_matrix(eye,[0,0,0],(0,1,0),40)
    weights=np.clip(mesh.vertices[:,1],0,1)
    result,stats=regional_ray_deform(mesh,matrix,eye,[[0,.6,.8]],[.08],weights,2.,.5)
    assert stats['outside_region_exact'] and stats['quality']['accepted']
    assert stats['max_front_vertex_error_pixels']<1e-8
    assert np.linalg.norm(result.vertices-original,axis=1).max()<=.05+1e-10
    np.testing.assert_array_equal(mesh.vertices,original)
    np.testing.assert_array_equal(mesh.faces,result.faces)
