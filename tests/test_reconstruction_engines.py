from types import SimpleNamespace
import sys
import numpy as np
import pytest,trimesh
from PIL import Image
from app.reconstruction_engines import MasterConfig,prepare_single_reference,reconstruct_master,validate_master
from app.master_benchmark import frame_master,placement_transform,metrics_summary,compare_geometry,outward_copy,screen_placement_transform


def test_common_reference_frame_keeps_aspect_and_rejects_empty_images():
    image=Image.new('RGBA',(120,80));image.paste((255,100,20,255),(10,20,110,60))
    prepared=prepare_single_reference(image);assert prepared.size==(512,512)
    x0,y0,x1,y1=prepared.getchannel('A').point(lambda x:255 if x>128 else 0).getbbox()
    assert abs((x1-x0)/(y1-y0)-2.5)<.05
    assert abs((x0+x1)/2-256)<2 and abs((y0+y1)/2-256)<2
    with pytest.raises(ValueError):prepare_single_reference(Image.new('RGBA',(32,32)))


@pytest.mark.parametrize('engine',['triposr-single','hunyuan-mini-single'])
def test_adapters_preserve_native_disconnected_details_without_game_budget(monkeypatch,engine):
    import app.reconstruction_engines as module
    body=trimesh.creation.icosphere(subdivisions=2);detail=trimesh.creation.box([.01,.01,.01]);detail.apply_translation([0,0,1.5]);mesh=trimesh.util.concatenate([body,detail])
    cuda=SimpleNamespace(is_available=lambda:True,manual_seed_all=lambda *_:None,reset_peak_memory_stats=lambda:None,max_memory_allocated=lambda:1234)
    monkeypatch.setitem(sys.modules,'torch',SimpleNamespace(cuda=cuda,manual_seed=lambda *_:None))
    if engine=='triposr-single':monkeypatch.setattr(module,'_triposr',lambda *a:(mesh.copy(),{}))
    else:
        import app.geometry
        monkeypatch.setattr(app.geometry,'generate_hunyuan',lambda *a,**kw:(mesh.copy(),{}))
    result,stats=reconstruct_master({'front':Image.new('RGBA',(512,512),'red')},MasterConfig(engine))
    assert len(result.faces)==len(mesh.faces) and len(result.split())==2
    assert not stats['fragment_cleanup'] and not stats['polygon_reduction'] and stats['conditioning_roles']==['front']


def test_engine_contract_rejects_unknown_seed_views_and_invalid_geometry():
    with pytest.raises(ValueError):MasterConfig('unknown')
    with pytest.raises(ValueError):MasterConfig('triposr-single',seed=42)
    with pytest.raises(ValueError):reconstruct_master({'left':Image.new('RGB',(64,64))},MasterConfig('triposr-single'))
    with pytest.raises(ValueError):validate_master(trimesh.Trimesh())


def test_canonical_frame_preserves_all_faces_and_uniform_geometry_scale():
    source=trimesh.creation.box([1,2,3]);before=source.vertices.copy();bounds=np.array([[-1,0,-1],[1,4,1]])
    result,transform=frame_master(source,bounds,90)
    assert np.array_equal(result.faces,source.faces) and np.array_equal(source.vertices,before)
    assert np.allclose(result.vertices,trimesh.transform_points(source.vertices,transform))
    assert np.allclose(np.linalg.svd(transform[:3,:3],compute_uv=False),4/3)
    assert np.allclose(result.bounds.mean(0),bounds.mean(0))
    p=np.array([.1,.2,.3,1.2]);center=bounds.mean(0);t=placement_transform(center,p)
    assert np.allclose(trimesh.transform_points(result.vertices,t),(result.vertices-center)*p[3]+center+p[:3])


def test_incomplete_reserved_geometry_is_not_reported_as_zero_error_or_accepted():
    metrics={'left':dict(valid=True,contour_pixels=2,iou=.9),'right':dict(valid=False,contour_pixels=None,iou=0)}
    result=metrics_summary(metrics,['left','right'])
    assert result['mean_contour_pixels']==2 and result['valid_views']==1 and not result['complete']
    assert not compare_geometry(metrics,metrics,['left','right'])['accepted']


def test_average_improvement_cannot_hide_a_reserved_view_regression():
    before={r:dict(valid=True,contour_pixels=10.,iou=.8) for r in ('left','right')}
    after={'left':dict(valid=True,contour_pixels=1.,iou=.95),'right':dict(valid=True,contour_pixels=11.,iou=.79)}
    assert not compare_geometry(before,after,['left','right'])['accepted']
    after['right']=dict(valid=True,contour_pixels=8.,iou=.85)
    assert compare_geometry(before,after,['left','right'])['accepted']


def test_outward_winding_corrects_dark_inverted_outputs_without_geometry_loss():
    source=trimesh.creation.icosphere(subdivisions=2);source.invert()
    assert source.volume<0
    corrected,report=outward_copy(source)
    assert corrected.volume>0 and source.volume<0
    assert np.array_equal(source.vertices,corrected.vertices)
    assert np.array_equal(np.sort(source.faces,axis=1),np.sort(corrected.faces,axis=1))
    assert report['changed_face_winding']==len(source.faces)


def test_frontal_fit_cannot_translate_object_center_along_the_camera_depth():
    from app.texturing import pose_matrix
    matrix=pose_matrix([.3,1.3,4.],[0.,.7,0.],(0,1,0),40);center=np.array([0.,1.,0.])
    transform=screen_placement_transform(matrix,center,[.2,-.3,1.2])
    moved=trimesh.transform_points([center],transform)[0]
    assert np.isclose((matrix@np.r_[center,1])[3],(matrix@np.r_[moved,1])[3])
