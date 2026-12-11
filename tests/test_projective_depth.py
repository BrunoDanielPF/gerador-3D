import numpy as np
import pytest,trimesh
from app.texturing import pose_matrix
from app.projective_depth import area_depth_span,transfer_depth


def scene():
    mesh=trimesh.creation.icosphere(subdivisions=2);mesh.apply_translation([0,1,0]);eye=np.array([.2,1.2,5.]);matrix=pose_matrix(eye,[0,1,0],(0,1,0),40)
    return mesh,eye,matrix


def test_depth_transfer_keeps_frontal_projection_faces_and_ground_band_exact():
    source,eye,matrix=scene();vertices=source.vertices.copy();result,report=transfer_depth(source,matrix,eye,1.5,.5)
    assert report['maximum_frontal_vertex_error_pixels']<1e-8
    assert report['maximum_displacement']<=report['displacement_limit']+1e-10
    assert report['ground_band_exact'] and report['protected_ground_vertices']>0
    assert np.array_equal(source.faces,result.faces) and np.array_equal(source.vertices,vertices)
    assert report['quality']['accepted'] and not report['self_intersection_certified']


def test_unit_factor_does_not_change_surface():
    source,eye,matrix=scene();result,report=transfer_depth(source,matrix,eye,1.,.25)
    assert np.array_equal(result.vertices,source.vertices) and report['maximum_displacement']==0


def test_area_depth_prior_has_positive_span_and_explicit_sampling():
    source,eye,matrix=scene();span=area_depth_span(source,matrix)
    assert span['span']>0 and span['surface_area_weighted'] and span['quantiles']==[.05,.95]
    with pytest.raises(ValueError):transfer_depth(source,matrix,eye+[1,0,1],1.2,.5)
    with pytest.raises(ValueError):transfer_depth(source,matrix,eye,2.,.5)
