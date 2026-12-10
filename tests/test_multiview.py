import json
import numpy as np
import trimesh
from PIL import Image
from app.multiview import MultiviewSampler
from app.paint_controls import prepare_paint_mesh,render_controls,orthographic_camera

def test_auxiliary_camera_has_expected_axes_and_finite_poles_without_vendor():
    for elevation,azimuth,expected in [(0,0,[0,1.45,0]),(0,90,[-1.45,0,0]),(90,0,[0,0,-1.45]),(-90,180,[0,0,1.45])]:
        matrix,eye=orthographic_camera(elevation,azimuth)
        assert np.isfinite(matrix).all()
        assert np.allclose(eye,expected,atol=1e-6)
        assert np.allclose((matrix@np.array([0,0,0,1]))[:2],0,atol=1e-6)

def test_paint_guides_keep_asymmetric_y_up_object_upright():
    base=trimesh.creation.box([1.5,.8,1]);base.apply_translation([0,.4,0])
    head=trimesh.creation.box([.45,.6,.5]);head.apply_translation([0,1.7,0])
    mesh,_=prepare_paint_mesh(trimesh.util.concatenate([base,head]));view=render_controls(mesh)[0]
    rows=np.where(view['mask'].any(axis=1))[0];middle=(rows.min()+rows.max())//2
    assert view['mask'][:middle].sum()<view['mask'][middle:].sum()

def test_multiview_projects_each_visible_side_and_rejects_empty_background(tmp_path):
    mesh=trimesh.creation.box([1,2,1]);paint,transform=prepare_paint_mesh(mesh)
    views=render_controls(paint,include_poles=True);records=[]
    colors=np.array([[1,0,0],[0,1,0],[0,0,1],[1,1,0],[1,0,1],[0,1,1]],float)
    for view,color in zip(views,colors):
        Image.new('RGB',(512,512),tuple(np.uint8(color*255))).save(tmp_path/f'paint-{view["tag"]}.png')
        records.append({k:view[k] for k in ('tag','matrix','eye','azimuth','elevation')})
    (tmp_path/'cameras.json').write_text(json.dumps({'transform':transform,'views':records,'image_y':'framebuffer'}))
    sampler=MultiviewSampler(mesh,tmp_path,fallback=lambda p:np.zeros((len(p),3)))
    normals=np.r_[np.eye(3),-np.eye(3)];points=normals*np.array([.5,1,.5])
    sampled=sampler.sample_surface(points,normals)
    for normal,color in zip(normals,sampled):
        facing=np.array([normal@sampler.rotation.T@np.asarray(v['eye']) for v in records])
        assert np.allclose(color,colors[facing.argmax()],atol=.01)
    assert np.allclose(sampler.sample_surface(np.array([[10,10,10]]),np.array([[1,0,0]])),0)
