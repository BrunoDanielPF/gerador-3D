import numpy as np
from PIL import Image
from app.body_paint import panel_candidates,observed_body_layer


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
