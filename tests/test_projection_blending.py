import numpy as np
from app.reference_views import ReferenceSetSampler

def test_compatible_blending_softens_color_seams_without_averaging_conflicting_features():
    sampler=ReferenceSetSampler.__new__(ReferenceSetSampler)
    sampler.blend_compatible=True;sampler.fallback=(0,0,0);sampler.coverage=[]
    a=np.array([[.5,.4,.3],[1,0,0]])
    b=np.array([[.56,.44,.36],[0,0,1]])
    sampler.observations=lambda p,n:iter([('front',a,np.ones(2),np.ones(2)),('left',b,np.ones(2),np.ones(2))])
    result=sampler.sample_surface(np.zeros((2,3)),np.ones((2,3)))
    assert np.allclose(result[0],(a[0]+b[0])/2)
    assert np.allclose(result[1],a[1])
    assert sampler.last_report['compatible_blended_fraction']==.5
