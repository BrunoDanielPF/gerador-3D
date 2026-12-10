import numpy as np
from PIL import Image
from app.body_paint import panel_candidates,observed_body_layer


def test_artwork_guard_preserves_dark_marks_and_edges_but_allows_flat_panels():
    from app.body_paint import artwork_guard
    rgb=np.full((48,48,3),[230,170,100],np.uint8);rgb[10:18,10:18]=[60,30,10]
    guard=artwork_guard(Image.fromarray(rgb))
    assert guard[10:18,10:18].all() and guard[8:20,8:20].any()
    assert not guard[30:40,30:40].any()


def test_coherent_body_source_must_participate_in_the_agreeing_pair():
    class Three:
        views=[(r,None,None,np.eye(4)) for r in ('back','back_left','back_right')]
        def observations(self,points,normals):
            for role,color in zip(('back','back_left','back_right'),[(.1,.2,.8),(.8,.5,.2),(.82,.52,.22)]):
                yield role,np.tile(color,(len(points),1)),np.ones(len(points)),np.ones(len(points))
    body={r:np.ones((512,512),bool) for r in ('back','back_left','back_right')};spare={r:np.zeros((512,512),bool) for r in body}
    output,changed,report=observed_body_layer(np.array([[0,0,0.]]),np.array([[0,0,-1.]]),np.zeros((1,3)),[0,0,0,1,1],Three(),body,spare,np.array([False]),coherent_sources=True)
    assert changed.all() and report['source_regions'][0]['role']=='back_left'
    np.testing.assert_allclose(output,[[.8,.5,.2]])


class Observations:
    views=[('back',None,None,np.eye(4)),('back_left',None,None,np.eye(4))]
    def __init__(self,second=(.8,.5,.2),visible=True):self.second=second;self.visible=visible
    def observations(self,points,normals):
        for role,color in [('back',(.8,.5,.2)),('back_left',self.second)]:
            yield role,np.tile(color,(len(points),1)),np.full(len(points),1 if self.visible or role=='back' else 0),np.ones(len(points))


def test_body_paint_requires_two_visible_agreeing_masks_and_preserves_spare_and_parts():
    points=np.array([[0,0,0],[.2,0,0],[.4,0,0]])
    normals=np.tile([0,0,-1.],(3,1));colors=np.zeros((3,3));parameters=[0,0,0,1,1]
    body={r:np.ones((512,512),bool) for r in ('back','back_left')};spare={r:np.zeros((512,512),bool) for r in body}
    spare['back'][250:262,302:314]=True;protected=np.array([False,False,True])
    output,changed,report=observed_body_layer(points,normals,colors,parameters,Observations(),body,spare,protected)
    assert changed.tolist()==[True,False,False]
    np.testing.assert_allclose(output[0],[.8,.5,.2]);np.testing.assert_array_equal(output[1:],colors[1:])
    assert report['protected_unchanged'] and not report['estimated_colors']
    for sampler in (Observations(second=(.2,.5,.8)),Observations(visible=False)):
        result,changed,_=observed_body_layer(points,normals,colors,parameters,sampler,body,spare,protected)
        assert not changed.any();np.testing.assert_array_equal(result,colors)


def test_panel_seeds_respect_alpha_and_expanded_component_exclusion():
    rgba=np.full((64,64,4),[240,170,100,255],np.uint8);rgba[:10,:,3]=0
    excluded=np.zeros((64,64),bool);excluded[24:40,24:40]=True
    seeds=panel_candidates(Image.fromarray(rgba),[0,0,63,63],excluded)
    from scipy.ndimage import binary_dilation
    assert seeds.any() and not seeds[:10].any() and not seeds[binary_dilation(excluded,iterations=5)].any()
