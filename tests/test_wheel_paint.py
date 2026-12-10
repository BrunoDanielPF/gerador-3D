import json,struct
import numpy as np
import pytest
import trimesh
from PIL import Image
from app.wheel_paint import WheelPaintSampler,WheelMasks
from app.texturing import SurfaceRenderer,TextureBaker,pose_matrix


class Base:
    def __init__(self):
        self.coverage=[];self.views=[('left',None,{},np.eye(4),None),('right',None,{},np.eye(4),None)]
    def sample_surface(self,p,n):
        self.last_labels=np.zeros(len(p));self.last_report={};self.last_diagnostics={}
        return np.tile([.8,.1,.8],(len(p),1))
    def observations(self,p,n):
        yield 'left',np.tile([.1,.8,.2],(len(p),1)),np.full(len(p),.5),np.ones(len(p))
        yield 'right',np.tile([.9,.1,.1],(len(p),1)),np.ones(len(p)),np.ones(len(p))


def test_tire_cannot_borrow_hub_pixels_even_inside_its_own_wheel_mask():
    masks=WheelMasks();masks[0]=('right',np.ones((512,512),bool))
    tire=np.zeros((512,512),bool);tire[:,:200]=True
    masks.subregions={1:tire,2:~tire}
    sampler=WheelPaintSampler(Base(),masks,{1:[.1,.1,.1],2:[.6,.4,.2]})
    points=np.array([[-.5,0,0],[.5,0,0],[-.5,0,0],[.5,0,0],[0,0,0]])
    colors=sampler.sample_surface_parts(points,np.tile([0,0,1],(5,1)),np.array([1,1,2,2,0]))
    np.testing.assert_allclose(colors,[[.9,.1,.1],[.1,.1,.1],[.6,.4,.2],[.9,.1,.1],[.8,.1,.8]])
    assert sampler.last_report['wheel_paint']['source_subregions'] is True


def test_wheel_source_requires_matching_instance_and_mask_not_just_visibility():
    mask=np.zeros((512,512),bool);mask[250:262,250:262]=True
    sampler=WheelPaintSampler(Base(),{1:('left',mask),0:('right',mask)},{1:[.2,.15,.1],3:[.3,.2,.1]})
    p=np.array([[0,0,0],[0,0,0],[.8,.8,0],[0,0,0]])
    colors=sampler.sample_surface_parts(p,np.tile([1,0,0],(4,1)),np.array([3,1,3,0]))
    assert np.allclose(colors[0],[.1,.8,.2]) # Higher-weight red belongs to the other wheel.
    assert np.allclose(colors[1],[.9,.1,.1])
    assert np.allclose(colors[2],[.3,.2,.1]) # Outside mask: explicit prior, no borrowed body paint.
    assert np.allclose(colors[3],[.8,.1,.8]) # Body unchanged.
    assert sampler.last_report['wheel_paint']['material_prior_fraction']==pytest.approx(1/3)
    with pytest.raises(ValueError,match='Unknown'):sampler.sample_surface_parts(p[:1],p[:1],np.array([9]))


def test_part_ids_reach_uv_sampler_and_survive_textured_glb_roundtrip(tmp_path):
    a=trimesh.creation.box();a.apply_translation([-.65,0,0])
    b=trimesh.creation.box();b.apply_translation([.65,0,0])
    mesh=trimesh.util.concatenate([a,b]);mesh.vertex_attributes['_PART_ID']=np.r_[np.zeros(len(a.vertices)),np.full(len(b.vertices),3)].astype('float32')[:,None]
    mesh.visual.vertex_colors=[120,100,80,255];matrix=pose_matrix([0,-4,1],[0,0,0])
    renderer=SurfaceRenderer(mesh)
    try:ref=Image.fromarray(np.uint8(np.clip(renderer.render(matrix,512),0,1)*255))
    finally:renderer.close()
    class Sampler:
        def sample_surface_parts(self,p,n,ids):
            assert set(np.unique(ids))=={0,3}
            assert np.all(ids[p[:,0]<0]==0) and np.all(ids[p[:,0]>0]==3)
            return np.where((ids==0)[:,None],[.2,.1,.8],[.1,.8,.2])
    baker=TextureBaker(mesh,ref,Sampler(),256,0,calibration=({'position':[0,-4,1],'projection_enabled':True},matrix))
    result=baker(mesh,'model.glb',tmp_path);result.export(tmp_path/'model.glb')
    loaded=trimesh.load(tmp_path/'model.glb',force='mesh')
    # The installed trimesh triangle loader drops custom attributes; inspect the
    # exported standard GLB accessor directly instead of claiming loader support.
    raw=(tmp_path/'model.glb').read_bytes();length=struct.unpack_from('<I',raw,12)[0]
    header=json.loads(raw[20:20+length]);primitive=header['meshes'][0]['primitives'][0]
    accessor=header['accessors'][primitive['attributes']['_PART_ID']];view=header['bufferViews'][accessor['bufferView']]
    offset=20+length+8+view.get('byteOffset',0)+accessor.get('byteOffset',0)
    ids=np.frombuffer(raw,dtype='<f4',count=accessor['count'],offset=offset)
    assert set(np.unique(ids))=={0,3}
    assert np.all(np.ptp(ids[loaded.faces],axis=1)==0)
    assert loaded.visual.kind=='texture'
