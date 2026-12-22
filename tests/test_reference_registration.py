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
