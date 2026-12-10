import numpy as np
import trimesh
import pytest
from PIL import Image
from app.projection_visibility import FirstHitVisibility
from app.reference_views import ReferenceSetSampler
from app.texturing import pose_matrix


def layers():
    front=trimesh.creation.box([.002,1,1]);front.apply_translation([.01,0,0])
    back=trimesh.creation.box([.002,1,1])
    return trimesh.util.concatenate([front,back])


def test_rays_reject_hidden_nearby_surface_and_preserve_scale_and_chunks():
    mesh=layers();points=np.array([[.011,0,0],[.001,0,0],[.011,.2,.2]])
    np.testing.assert_array_equal(FirstHitVisibility(mesh).visible(points,[3,0,0],chunk_size=2),[True,False,True])
    mesh.apply_scale(100)
    np.testing.assert_array_equal(FirstHitVisibility(mesh).visible(points*100,[300,0,0]),[True,False,True])


def test_texture_cannot_pass_through_a_thin_foreground_layer():
    mesh=layers();eye=[3,0,0]
    views={'front':(Image.new('RGBA',(512,512),(255,0,0,255)),{'position':eye},pose_matrix(eye,[0,0,0]))}
    points=np.array([[.011,0,0],[.001,0,0]]);normals=np.tile([1,0,0],(2,1))
    old=ReferenceSetSampler(mesh,views,fallback=(.2,.3,.4));new=ReferenceSetSampler(mesh,views,fallback=(.2,.3,.4),precise_visibility=True)
    np.testing.assert_allclose(old.sample_surface(points,normals),[[1,0,0],[1,0,0]])
    np.testing.assert_allclose(new.sample_surface(points,normals),[[1,0,0],[.2,.3,.4]])
    assert new.last_report['first_hit_visibility']['views']['front']['ray_rejected']==1


def test_empty_queries_and_surface_behind_camera_return_no_false_hits():
    checker=FirstHitVisibility(layers())
    assert checker.visible(np.empty((0,3)),[3,0,0]).size==0
    assert not checker.visible([[4,0,0]],[3,0,0])[0]


def test_precise_visibility_is_optional_and_requires_multiview():
    from app.models3d import Reconstruction
    assert not Reconstruction(asset_id='x').precise_visibility
    with pytest.raises(ValueError,match='multivista'):Reconstruction(asset_id='x',precise_visibility=True)
    assert Reconstruction(asset_id='x',engine='hunyuan-mv',precise_visibility=True).precise_visibility
