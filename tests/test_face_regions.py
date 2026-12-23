import numpy as np
from PIL import Image, ImageDraw
from app.face_regions import detect_regions, cheek_field


def fixture():
    heads={role:(200,100,320,200) for role in ('front','left','right')}
    images={role:Image.new('RGBA',(512,512),'white') for role in heads}
    front=ImageDraw.Draw(images['front'])
    for x in (230,290):
        front.ellipse((x-8,145,x+8,151),'black')
    for role,x,sign in [('left',230,1),('right',290,-1)]:
        draw=ImageDraw.Draw(images[role])
        draw.ellipse((x-8,145,x+8,151),'black')
        for y in (154,163):
            m=x+sign*20
            draw.rectangle((m-7,y,m+7,y+3),'black')
    return images,heads


def test_require_views_and_agreement():
    images,heads=fixture()
    regions=detect_regions(images,heads)
    assert len(regions['eyes'])==2 and len(regions['whiskers'])==2
    ImageDraw.Draw(images['right']).rectangle((260,160,280,170),'white')
    assert 'whiskers' not in detect_regions(images,heads)
    images['right']=Image.new('RGBA',(512,512),'white')
    assert not detect_regions(images,heads)
    del images['right']
    assert not detect_regions(images,heads)


def test_cheeks_keep_center_and_other_heights():
    images,heads=fixture()
    regions=detect_regions(images,heads)
    paint=cheek_field(images,heads,regions,np.ones(3))
    colors=np.tile([.7,.6,.5],(5,1))
    original=colors.copy()
    paint(np.array([0.,1.04,-1.04,1.04,-1.04]),np.array([154,154,154,120,190]),colors)
    np.testing.assert_array_equal(colors[[0,3,4]],original[[0,3,4]])
    assert colors[1:3].max()<.01


def test_ambiguous_pair_is_rejected():
    images,heads=fixture()
    draw=ImageDraw.Draw(images['front'])
    for x in (230,290):
        draw.ellipse((x-8,133,x+8,139),'black')
    assert not detect_regions(images,heads)


def test_local_depth_can_accept_mouth_and_keep_eye_level(tmp_path):
    import trimesh
    from app.region_shape import profiles, refine_bands
    images,heads=fixture()
    ImageDraw.Draw(images['front']).rectangle((250,171,270,180),'black')
    for role,image in images.items():
        image.save(tmp_path/(role+'.png'))
    views={r:[dict(label='a head',box=box,score=.9)] for r,box in heads.items()}
    mesh=trimesh.creation.icosphere(subdivisions=5)
    levels=np.linspace(.18,.39,27)
    base=profiles(mesh,levels)
    target={key:val.copy() for key,val in base.items()}
    target['left'][:,0]+=.02
    target['right'][:,1]-=.02
    low=levels>.32
    target['front_left'][low,0]+=.01
    target['front_right'][low,1]-=.01
    result,stats=refine_bands(mesh,mesh,levels,target,base,views,tmp_path)
    assert stats['mouth']['applied'] and not stats['eyes']['applied']
    np.testing.assert_array_equal(mesh.vertices[:,:2],result.vertices[:,:2])
    unaffected=(mesh.vertices[:,1]<.20)|(mesh.vertices[:,1]>.40)
    np.testing.assert_array_equal(mesh.vertices[unaffected],result.vertices[unaffected])


def test_raised_cheeks_keep_the_centerline():
    images,heads=fixture()
    regions=detect_regions(images,heads)
    paint=cheek_field(images,heads,regions,np.ones(3))
    color=np.full((3,3),.4)
    paint(np.array([0.,1.,-1.]),np.full(3,158.),color,np.array([0.,1.,-1.]),np.full(3,.9))
    np.testing.assert_allclose(color[0],.4)
    np.testing.assert_allclose(color[1],color[2])
    assert color[1].max()<.2
