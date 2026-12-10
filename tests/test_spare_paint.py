import numpy as np
from app.spare_paint import box_registration,spare_membership,spare_color_layer,body_source_without_spare,spare_surface_votes,repair_body_projection


def test_component_registration_maps_box_without_changing_the_eye():
    transform,report=box_registration([100,150,200,250],[104,148,209,246])
    assert report['accepted']
    pixels=np.array([[100,150],[200,250]]);ndc=pixels/511*np.array([2,-2])+[-1,1]
    clip=np.column_stack([ndc,np.zeros(2),np.ones(2)])@transform.T
    projected=(clip[:,:2]*[.5,-.5]+.5)*511
    np.testing.assert_allclose(projected,[[104,148],[209,246]])
    assert not box_registration([100,150,200,250],[130,150,230,250])[1]['accepted']


def test_spare_membership_preserves_body_and_classifies_only_bounded_rear_surface():
    points=np.array([[0,0,-.2],[.9,0,0],[0,0,.9],[2,0,0]])
    np.testing.assert_array_equal(spare_membership(points,np.tile([0,0,-1],(4,1)),[0,0,0,1,.4]),[10,9,0,0])


def test_spare_layer_rejects_car_pixels_and_keeps_body_exact():
    points=np.array([[0,0,-.2],[.9,0,0],[2,0,0]]);normals=np.tile([0,0,-1],(3,1));original=np.tile([.8,.6,.3],(3,1))
    matrix=np.eye(4)
    class Sampler:
        views=[('back',None,None,matrix,None),('back_left',None,None,matrix,None)]
        def observations(self,p,n):
            yield 'back',np.tile([.9,.5,.1],(len(p),1)),np.ones(len(p)),np.ones(len(p))
            yield 'back_left',np.tile([0,1,0],(len(p),1)),np.full(len(p),2.),np.ones(len(p))
    mask=np.ones((512,512),bool);empty=np.zeros_like(mask)
    colors,labels,report=spare_color_layer(points,normals,original,[0,0,0,1,.4],Sampler(),{'back':mask,'back_left':empty},{'back':[0,0,511,511],'back_left':[0,0,511,511]},{9:[.3,.2,.1],10:[.9,.5,.1]})
    np.testing.assert_array_equal(colors[labels==0],original[labels==0]);assert report['body_unchanged']
    assert not np.any(np.all(colors==[0,1,0],axis=1))
    np.testing.assert_array_equal(colors[0],original[0]);assert report['frontal_artwork_unchanged']


def test_hidden_body_source_excludes_spare_graphics_and_preserves_other_pixels():
    from PIL import Image
    rgba=np.full((512,512,4),255,np.uint8);rgba[:,:,:3]=[220,180,120];mask=np.zeros((512,512),bool);mask[220:290,200:310]=True;rgba[mask,:3]=[255,0,0]
    image=Image.fromarray(rgba);filled,valid,excluded=body_source_without_spare(image,mask)
    assert valid[mask].all();np.testing.assert_allclose(filled[mask],np.tile(np.array([220,180,120])/255,(mask.sum(),1)))
    np.testing.assert_array_equal(filled[~excluded],rgba[~excluded,:3]/255)
    rgba[:,:,3]=0
    assert not body_source_without_spare(Image.fromarray(rgba),mask)[1].any()


def test_contradictory_component_votes_are_unknown_and_never_repainted_as_body():
    points=np.array([[0,0,0],[.2,0,0],[.4,0,0]]);normals=np.tile([1,0,0],(3,1));matrix=np.eye(4)
    class Sampler:
        views=[(r,None,None,matrix,None) for r in ['a','b','c']]
        def observations(self,p,n):
            for role in ['a','b','c']:yield role,np.zeros((len(p),3)),np.ones(len(p)),np.ones(len(p))
    masks={r:np.zeros((512,512),bool) for r in ['a','b','c']};masks['a'][250:262,250:262]=True
    labels,report=spare_surface_votes(points,normals,[0,0,0,1,.4],Sampler(),masks)
    assert labels[0]==-1 and report['uncertain_texels']>0
    original=np.tile([.3,.2,.1],(3,1));source=np.ones((512,512,3));valid=np.ones((512,512),bool)
    output,repainted,_=repair_body_projection(points,normals,original,labels,[0,0,0,1,.4],matrix,source,valid)
    assert not repainted[labels<0].any();np.testing.assert_array_equal(output[labels<0],original[labels<0])
    assert repainted[labels==0].any()
