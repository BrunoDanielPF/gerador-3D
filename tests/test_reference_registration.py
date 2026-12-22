import numpy as np
import pytest
from scipy.ndimage import map_coordinates
from app.reference_registration import register


def test_align_translated_contour_with_fixed_interior():
    a=np.zeros((160,160),bool)
    a[24:136,24:136]=True
    b=np.roll(a,5,axis=1)
    flow=register(a,b)
    warped=map_coordinates(b,np.indices(a.shape)+flow,order=0)
    assert (warped!=a).sum()<(b!=a).sum()*.3
    assert np.linalg.norm(flow[:,80,80])<.01
    assert np.linalg.norm(flow,axis=0).max()<=10.00001
    dy,dx=np.gradient(flow[0])
    ey,ex=np.gradient(flow[1])
    assert np.min((1+dy)*(1+ex)-dx*ey)>.25


def test_identity_and_invalid_inputs():
    a=np.eye(64,dtype=bool)
    assert not register(a,a).any()
    assert not register(a,~np.ones_like(a)).any()
    with pytest.raises(ValueError):
        register(a,a[:-1])


def test_projection_samples_rendered_pixel_center():
    from app.reference_views import ReferenceSetSampler
    sampler=ReferenceSetSampler.__new__(ReferenceSetSampler)
    sampler.extent=1
    image=np.zeros((512,512,4))
    depth=np.zeros_like(image)
    x,y=42,74
    point=np.array([[(x+.5)/256-1,1-(y+.5)/256,0]])
    image[y,x]=1
    depth[y,x]=[*point[0],1.]
    sampler.views=[('front',image,dict(position=[*point[0,:2],1]),np.eye(4),depth)]
    _,rgb,w,_=next(sampler.observations(point,np.array([[0.,0.,1.]]),pixel_centers=True))
    np.testing.assert_array_equal(rgb,np.ones((1,3)))
    assert w[0]==1.
