import numpy as np
import trimesh
from PIL import Image, ImageDraw
from app.portrait import portrait, portrait_field, transfer_to_lod
from app.texturing import SurfaceRenderer


def fixture():
    front=Image.new('RGBA',(512,512),'white')
    draw=ImageDraw.Draw(front)
    for x in (243,269):
        draw.rectangle((x-2,139,x+2,147),'black')
        draw.rectangle((x-5,130,x+5,133),'black')
    views={r:[dict(label='a head',score=.7,box=[220,117,292,184])]
           for r in ('front','left','right','front_left','front_right')}
    views['front'].append(dict(label='mouth',score=.6,box=[241,159,271,171]))
    return front,views


def test_portrait_requires_pupils_mouth_and_profiles():
    front,views=fixture()
    marks=portrait(front,views)
    assert [eye[1] for eye in marks['eyes']]==[139,139]
    for role in ('left','right','front_left','front_right'):
        assert portrait(front,{k:v for k,v in views.items() if k!=role}) is None
    clipped=front.copy()
    ImageDraw.Draw(clipped).rectangle((240,137,246,148),'white')
    assert portrait(clipped,views) is None
    views['front'].pop()
    assert portrait(front,views) is None


def test_local_paint_preserves_background_and_brows():
    front,views=fixture()
    mesh=trimesh.creation.icosphere(subdivisions=6)
    paint=portrait_field(mesh,front,views)
    assert paint is not None
    pts=np.array([[0,.41,.92],[0,.41,-.92],[0,.50,.86],[.20,.41,.92]])
    prior=np.zeros_like(pts)
    result=paint(pts,prior)
    assert result[0].min()>.90
    np.testing.assert_array_equal(result[1:],prior[1:])


def test_failed_transfer_is_noop(tmp_path):
    m=trimesh.creation.icosphere(subdivisions=2)
    altered=m.copy()
    altered.vertices[:,2]*=.99
    lod=m.copy()
    report=transfer_to_lod(m,altered,tmp_path,{})(lod)
    assert not report['applied']
    np.testing.assert_array_equal(m.vertices,lod.vertices)


def test_only_closed_single_sided_texture_uses_prepass():
    for opened,double in [(False,False),(True,False),(False,True)]:
        m=trimesh.creation.box()
        if opened:
            m.update_faces(np.arange(len(m.faces)-1))
        mat=trimesh.visual.material.PBRMaterial(baseColorTexture=Image.new('RGB',(4,4),'red'),doubleSided=double)
        m.visual=trimesh.visual.TextureVisuals(uv=np.full((len(m.vertices),2),.5),material=mat)
        rr=SurfaceRenderer(m)
        try:
            assert rr.depth_prepass==(not opened and not double)
            for _ in range(2):
                image=rr.render(np.eye(4),64)
                assert image[32,32,0]>.99
        finally:
            rr.close()
