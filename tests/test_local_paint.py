import numpy as np
import pytest
import trimesh
from app.local_paint import complete_local_paint,surface_patches,recorded_paint_masks
from app.texturing import rasterize_uv


def fixture():
    mesh=trimesh.creation.box()
    face=int(np.argmax(mesh.face_normals[:,2]));center=mesh.triangles_center[face]
    angles=np.arange(8)*np.pi/4
    points=np.vstack([center+np.column_stack([np.cos(angles),np.sin(angles),np.zeros(8)])*.002,center])
    normals=np.tile([0,0,1.],(9,1));colors=np.tile([.8,.7,.2],(9,1));colors[-1]=[.2,.3,.4]
    return mesh,points,normals,colors,np.r_[np.ones(8,bool),False],np.full(9,face)


def test_only_small_unobserved_gap_with_consensus_is_filled():
    mesh,p,n,c,o,f=fixture();result,filled,report=complete_local_paint(mesh,p,n,c,o,f)
    assert filled.sum()==1 and filled[-1]
    np.testing.assert_array_equal(result[o],c[o]);np.testing.assert_allclose(result[-1],[.8,.7,.2])
    assert report['observed_unchanged']
    p[-1,0]+=.1
    assert not complete_local_paint(mesh,p,n,c,o,f)[1].any()


def test_edges_disagreeing_colors_and_opposite_normals_are_not_filled():
    mesh,p,n,c,o,f=fixture();c[0]=[1,0,0]
    assert not complete_local_paint(mesh,p,n,c,o,f)[1].any()
    c[0]=c[1];n[-1]*=-1
    assert not complete_local_paint(mesh,p,n,c,o,f)[1].any()
    n[-1]*=-1;f[-1]=int(np.argmin(mesh.face_normals[:,2]))
    assert not complete_local_paint(mesh,p,n,c,o,f)[1].any()


def test_disconnected_nearby_surfaces_and_part_ids_remain_separate():
    a=trimesh.creation.box();b=a.copy();b.apply_translation([0,0,.001]);mesh=trimesh.util.concatenate([a,b])
    patches=surface_patches(mesh)
    assert not set(patches[:len(a.faces)])&set(patches[len(a.faces):])
    mesh=trimesh.creation.box();mesh.vertex_attributes['_PART_ID']=np.arange(len(mesh.vertices))
    with pytest.raises(ValueError,match='identities'):surface_patches(mesh)


def test_uv_raster_records_triangle_ids_without_changing_default_output():
    mesh=trimesh.creation.box();indices=np.array([[0,1,2],[3,4,5]]);mapping=np.array([0,1,2,3,4,5]);uv=np.array([[.1,.1],[.4,.1],[.1,.4],[.6,.6],[.9,.6],[.6,.9]])
    p,n=rasterize_uv(mesh,indices,uv,mapping,64,record_faces=True);assert set(np.unique(n[:,:,3]))=={0,1,2}
    p2,n2=rasterize_uv(mesh,indices,uv,mapping,64);np.testing.assert_array_equal(p,p2);assert set(np.unique(n2[:,:,3]))=={0,1}


def test_recorded_provenance_protects_regional_paint_and_unknown_diagnostic_colors():
    conflicts=np.uint8(np.array([[[.15,.65,.35],[.22,.25,.3],[.22,.25,.3],[0,0,0]]])*255)
    head=np.uint8(np.array([[[.12,.4,.75],[1,.45,.05],[.12,.4,.75],[.12,.4,.75]]])*255)
    observed,missing,protected=recorded_paint_masks(conflicts,head)
    np.testing.assert_array_equal(observed,[[True,False,False,False]])
    np.testing.assert_array_equal(missing&~protected,[[False,False,True,False]])
    with pytest.raises(ValueError,match='dimensions'):recorded_paint_masks(conflicts,head[:,:,:2])


def test_completion_is_scale_invariant_and_observed_only_input_is_unchanged():
    mesh,p,n,c,o,f=fixture();a,mask,_=complete_local_paint(mesh,p,n,c,o,f)
    mesh.apply_scale(13);b,scaled,_=complete_local_paint(mesh,p*13,n,c,o,f)
    np.testing.assert_array_equal(a,b);np.testing.assert_array_equal(mask,scaled)
    result,filled,_=complete_local_paint(mesh,p*13,n,c,np.ones(9,bool),f)
    np.testing.assert_array_equal(result,c);assert not filled.any()


def test_texture_baker_keeps_observed_and_regionally_protected_samples(tmp_path):
    from PIL import Image
    from app.texturing import TextureBaker,pose_matrix
    mesh=trimesh.creation.box();mesh.visual.vertex_colors=[180,120,60,255]
    class GapSampler:
        def sample_surface(self,points,normals):
            self.last_observed=np.abs(points[:,0])>.008
            self.last_protected=points[:,1]>0
            self.last_diagnostics={}
            return np.where(self.last_observed[:,None],[.2,.3,.8],[.65,.42,.22])
    sampler=GapSampler();eye=[0,-3,1]
    baker=TextureBaker(mesh,Image.new('RGBA',(512,512),'white'),sampler,1024,0,calibration=({'position':eye,'projection_enabled':True},pose_matrix(eye,[0,0,0])))
    baker.local_paint_completion=True;baker(mesh,'model.glb',tmp_path)
    report=baker.last_stats['paint_completion'];assert report['applied_texels']>0 and report['protected_texels']>0
    diagnostic=sampler.last_diagnostics['paint-completion'];filled=np.all(np.isclose(diagnostic,[.7,.2,.95]),axis=1)
    assert not filled[sampler.last_observed].any() and not filled[sampler.last_protected].any()


def test_local_completion_request_requires_visibility_and_multiview():
    from app.models3d import Reconstruction
    for settings in [{},{'engine':'hunyuan-mv'}]:
        with pytest.raises(ValueError,match='lacunas'):Reconstruction(asset_id='x',local_paint_completion=True,**settings)
    assert Reconstruction(asset_id='x',engine='hunyuan-mv',precise_visibility=True,local_paint_completion=True).local_paint_completion
