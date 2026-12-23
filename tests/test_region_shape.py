import numpy as np
import trimesh
from PIL import Image, ImageDraw
from app.region_shape import refine, wheel_field, TRAIN, CHECK
from app.biped import accessory_weights


def views():
    items=[dict(label='a car wheel',score=.8,box=[x,340,x+80,420]) for x in (100,330)]
    head=dict(label='a head',score=.8,box=[120,51,392,180])
    return {role:[head,*items] for role in TRAIN}


def test_held_out_views_and_body(tmp_path,monkeypatch):
    body=trimesh.creation.box([2,1.36,2]).apply_translation([0,.68,0])
    head=trimesh.creation.icosphere(subdivisions=4).apply_scale([.6,.32,.6]).apply_translation([0,1.68,0])
    mesh=body+head
    def draw(roles,radius):
        for role in roles:
            im=Image.new('RGBA',(512,512))
            pen=ImageDraw.Draw(im)
            pen.rectangle((51,182,461,461),'white')
            pen.ellipse((256-radius,51,256+radius,182),'white')
            im.save(tmp_path/(role+'.png'))
    draw(TRAIN,102)
    # The square base is sqrt(2) wider in the diagonal cameras.
    draw(CHECK,round(102/np.sqrt(2)))
    result,report=refine(mesh,tmp_path,views())
    assert report['applied']
    np.testing.assert_array_equal(result.vertices[:8],body.vertices)
    np.testing.assert_array_equal(result.vertices[:,1],mesh.vertices[:,1])
    from app import region_shape
    agreement=region_shape.normal_agreement
    checks=[]
    def reject_full_step(*args):
        checks.append(agreement(*args))
        return -.5 if len(checks)==1 else checks[-1]
    with monkeypatch.context() as patch:
        patch.setattr(region_shape,'normal_agreement',reject_full_step)
        result,report=refine(mesh,tmp_path,views())
        assert len(checks)==2 and report['strength']==.85 and report['applied']
        np.testing.assert_array_equal(result.vertices[:8],body.vertices)
        patch.setattr(region_shape,'normal_agreement',lambda *_:0.)
        assert refine(mesh,tmp_path,views())[0] is mesh
    draw(CHECK,round(123/np.sqrt(2)))
    assert refine(mesh,tmp_path,views())[0] is mesh
    assert refine(mesh,tmp_path,{})[0] is mesh


def test_separate_sides_and_protected_body(tmp_path):
    for role,color in [('left','red'),('right','blue')]:
        Image.new('RGBA',(512,512),color).save(tmp_path/(role+'.png'))
    mesh=trimesh.creation.box([2,2,2]).apply_translation([0,1,0])
    plan=dict(kind='wheels',fit=dict(rms_pixels=1,parameters=[.8,.5,-.5,.3,.3,.2]))
    paint=wheel_field(mesh,tmp_path,views(),plan,2)
    points=np.array([[.9,.3,.5],[-.9,.3,.5],[.9,.7,.5],[0,.3,.5]])
    np.testing.assert_allclose(paint(points,np.zeros_like(points)),[[1,0,0],[0,0,1],[0,0,0],[0,0,0]])
    plan['fit']['rms_pixels']=7
    assert wheel_field(mesh,tmp_path,views(),plan,2) is None


def test_prop_follows_forearm_only_in_front():
    rig=dict(height=1,accessories={'fishing rod':dict(sign=-1,inner=.2,low=.4)})
    v=np.array([[-.3,.8,.2],[.3,.8,.2],[-.3,.8,-.2],[-.3,.1,.2]])
    np.testing.assert_array_equal(accessory_weights(v,rig)['ElbowR'],[1,0,0,0])


def test_regional_options_are_explicit():
    from app.models3d import Reconstruction
    import pytest
    settings=Reconstruction(asset_id='test')
    assert not settings.regional_head and not settings.wheel_atlas
    for options in [dict(regional_head=True),dict(wheel_atlas=True),
                    dict(engine='hunyuan-mv',export_mode='game',wheel_atlas=True,regular_wheels=True)]:
        with pytest.raises(ValueError):
            Reconstruction(asset_id='test',**options)


def test_eye_transfer_needs_matching_pair_and_profile():
    from app.frontal_field import frontal_field
    mesh=trimesh.creation.icosphere(subdivisions=4)
    front=Image.new('RGBA',(512,512),'orange')
    draw=ImageDraw.Draw(front)
    evidence=views()
    for role in ('front','left','right'):
        evidence[role][0]['box']=[200,80,312,180]
    for x in (225,287):
        box=[x-6,123,x+6,130]
        draw.ellipse(box,'black')
        evidence['front'].append(dict(label='eye',score=.5,box=box))
    prior=frontal_field(mesh,front,evidence)
    assert not prior.eye_anchor
    evidence['left'].append(dict(label='eye',score=.5,box=[240,123,250,130]))
    updated=frontal_field(mesh,front,evidence)
    assert updated.eye_anchor
    points=np.array([[0,.50,.9],[0,.45,.9],[0,0,.9],[0,.5,-.9]])
    colors=np.zeros_like(points)
    np.testing.assert_allclose(updated(points,colors),prior(points,colors))
    evidence['front'].pop()
    assert not frontal_field(mesh,front,evidence).eye_anchor


def test_muzzle_requires_consistent_profiles(tmp_path):
    from app.region_shape import fit_muzzle, profiles, ANGLES
    mesh=trimesh.creation.icosphere(subdivisions=4)
    levels=np.linspace(.08,.30,27)
    base=profiles(mesh,levels)
    target={r:base[r].copy() for r in ANGLES}
    evidence={'front':[dict(label='nose',score=.8,box=[250,100,262,110])]}
    Image.new('RGBA',(512,512),'white').save(tmp_path/'front.png')
    def apply():
        return fit_muzzle(mesh,mesh,evidence,target,levels,base,tmp_path)
    target['left'][:,0]+=.03
    target['right'][:,1]+=.03
    assert apply()[0] is mesh
    target['right'][:,1]-=.06
    assert apply()[0] is mesh  # No gain in the diagonal views.
