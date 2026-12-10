import numpy as np
import trimesh
from PIL import Image
from app.parts import select_head,select_nose
from app.reference_views import CoherentHeadSampler
from app.texturing import pose_matrix
from app.vehicle_structure import fit_vehicle_wheels,constrained_vehicle_lod,select_road_wheels
from app.structure import wheel_ring,project_points

def test_head_detection_rejects_larger_animal_box_and_low_confidence():
    large={'box':[120,60,340,230],'score':.42,'label':'animal head'}
    precise={'box':[200,65,335,185],'score':.28,'label':'animal head'}
    assert select_head([large,precise]) is precise
    assert select_head([dict(precise,score=.1)]) is None
    assert select_nose([{'box':[0,0,512,512],'score':.9,'label':'nose'}]) is None

def test_conflicting_side_muzzle_is_removed_and_frontal_muzzle_preserved():
    mesh=trimesh.creation.box();mesh.visual.vertex_colors=[180,130,60,255]
    front_camera={'position':[0,-3,0]};side_camera={'position':[3,0,0],'nose_box':[0,0,512,512]}
    front=(Image.new('RGBA',(512,512),(180,60,30,255)),front_camera,pose_matrix(front_camera['position'],[0,0,0]))
    side=(Image.new('RGBA',(512,512),(90,40,20,255)),side_camera,pose_matrix(side_camera['position'],[0,0,0]))
    class Region:
        nose_box=np.array([220,220,292,292]);fur_color=np.array([.85,.55,.25])
        def mask(self,p):return np.ones(len(p),bool)
    sampler=CoherentHeadSampler(mesh,{'front':front,'left':side},Region(),{'front_left':side})
    colors=sampler.sample_surface(np.array([[0,-.5,0],[.5,0,0]]),np.array([[0,-1,0],[1,0,0]]))
    assert np.allclose(colors[0],np.array([180,60,30])/255)
    assert np.allclose(colors[1],Region.fur_color)
    assert sampler.last_report['rejected_muzzle_projection_fraction_of_head']==.5
    assert 'muzzle-rejections' in sampler.last_diagnostics

def test_two_view_wheel_fit_preserves_ground_symmetry_and_lod_budget():
    expected=np.array([.5,.52,-.48,.22,.22,.16]);cameras={};detections={}
    for role,side in [('left',1),('right',-1)]:
        matrix=pose_matrix([side*3,.35,0],[0,.65,0],(0,1,0));cameras[role]=matrix;items=[]
        for rear in (False,True):
            pixels=project_points(wheel_ring(expected,rear,side),matrix,512)
            # Detection boxes are the complete projected tire outline.
            items.append({'box':np.r_[pixels.min(axis=0),pixels.max(axis=0)].tolist(),'score':.9,'label':'a wheel'})
        detections[role]=items
    actual,report=fit_vehicle_wheels(cameras,detections,width=1.2)
    assert report['applied'] and report['rms_pixels']<1
    assert abs(actual[3]-actual[4])<1e-8
    assert np.allclose(actual[:3],expected[:3],atol=.03)
    body=trimesh.creation.icosphere(subdivisions=2,radius=.5);body.apply_translation([0,.8,0])
    result,stats=constrained_vehicle_lod(body,actual,1000,16)
    assert len(result.faces)<=1000 and stats['wheel_triangles']>0
    assert len(select_road_wheels([{'box':[0,0,512,512],'score':1,'label':'wheel'}]))==0

def test_wheel_lods_scale_consistently_and_adapt_to_mobile_budget():
    parameters=np.array([.5,.52,-.48,.22,.22,.16])
    body=trimesh.creation.icosphere(subdivisions=2,radius=.5);body.apply_translation([0,.8,0])
    original,_=constrained_vehicle_lod(body,parameters,1000,16)
    tiny_body=body.copy();tiny_body.apply_scale(.025)
    tiny,_=constrained_vehicle_lod(tiny_body,parameters*.025,1000,16)
    assert np.allclose(tiny.bounds/.025,original.bounds)
    mobile,stats=constrained_vehicle_lod(body,parameters,375,12)
    assert len(mobile.faces)<=375 and stats['segments']==8


def test_eye_guard_rejects_side_duplicate_without_reporting_a_muzzle_rejection():
    mesh=trimesh.creation.box();mesh.visual.vertex_colors=[180,130,60,255]
    front_camera={'position':[0,-3,0]}
    side_camera={'position':[3,0,0],'nose_box':[0,0,1,1],'eye_boxes':[[0,0,512,512]]}
    front=(Image.new('RGBA',(512,512),(180,60,30,255)),front_camera,pose_matrix(front_camera['position'],[0,0,0]))
    side=(Image.new('RGBA',(512,512),(30,15,5,255)),side_camera,pose_matrix(side_camera['position'],[0,0,0]))
    class Region:
        nose_box=np.array([0,0,1,1]);fur_color=np.array([.85,.55,.25]);eye_boxes=[[240,240,270,270]]
        def mask(self,p):return np.ones(len(p),bool)
    sampler=CoherentHeadSampler(mesh,{'front':front},Region(),{'front_left':side})
    colors=sampler.sample_surface(np.array([[0,-.5,0],[.5,-.49,0],[.5,0,0]]),np.array([[0,-1,0],[.707,-.707,0],[1,0,0]]))
    assert np.allclose(colors[0],np.array([180,60,30])/255) and np.allclose(colors[1],Region.fur_color)
    # A side-only eye remains when the frontal reference cannot observe it.
    assert np.allclose(colors[2],np.array([30,15,5])/255)
    assert sampler.last_report['rejected_eye_projection_fraction_of_head']==1/3
    assert sampler.last_report['rejected_muzzle_projection_fraction_of_head']==0
    assert 'eye-rejections' in sampler.last_diagnostics


def test_requested_closed_eye_alignment_abstains_before_local_patch_projection(tmp_path,monkeypatch):
    import app.head_projection as projection
    import app.region_masks as segmentation
    mesh=trimesh.creation.icosphere(subdivisions=2)
    class Region:
        boxes=[('front',None,None),('left',None,None)]
        def __init__(self,*args):pass
        def mask(self,points):return np.arange(len(points))<len(points)//5
    monkeypatch.setattr(projection,'HeadRegion',Region)
    monkeypatch.setattr(segmentation,'closed_eye_regions',lambda *a:[])
    def forbidden(*a,**kw):raise AssertionError('No local camera fit is allowed without the required closed-eye features.')
    monkeypatch.setattr(projection,'fit_reference_camera',forbidden)
    for role in ('front','front_left','front_right'):Image.new('RGBA',(512,512),(150,100,70,255)).save(tmp_path/f'{role}.png')
    parts={'detections':{},'landmarks':{'front':{'nose_box':[200,240,300,300]}}}
    masks={r:np.full((512,512),255,dtype='uint8') for r in ('front','front_left','front_right','left','right')}
    for available_masks in (masks,{}):
        region,patches,report=projection.build_head_alignment(mesh,{},parts,tmp_path,region_masks=available_masks)
        assert region is None and not patches and not report['applied']
        assert not report['eye_projection_guard']['applied'] and 'global projection preserved' in report['reason']
