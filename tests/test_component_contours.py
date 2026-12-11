import numpy as np
import pytest
from app.component_contours import envelope_mask,contour_metrics,transform_component,fit_component_contours
from app.texturing import pose_matrix


def observations():
    from itertools import product
    points=np.array(list(product((-.4,.4),(-.5,.5),(-.3,.3))))
    matrices={r:pose_matrix(p,(0,0,0),(0,1,0),40) for r,p in [('front',(0,0,3)),('left',(3,0,0)),('oblique',(2,0,2))]}
    return points,matrices


def test_contour_metrics_detect_shift_without_claiming_identity():
    a=np.zeros((64,64),bool);a[15:45,20:40]=True
    assert contour_metrics(a,a)['chamfer_pixels']==0
    assert contour_metrics(a,np.roll(a,4,axis=1))['chamfer_pixels']>0
    assert not contour_metrics(a,np.zeros_like(a))['valid']
    with pytest.raises(ValueError):contour_metrics(a,a[:10])


def test_registration_cannot_read_heldout_mask_to_choose_parameters():
    points,matrices=observations();original=points.copy()
    moved=transform_component(points,[.02,.015,0,1])
    masks={r:envelope_mask(moved,m,96) for r,m in matrices.items()}
    _,a=fit_component_contours(points,matrices,masks,['front','left'],['oblique'],size=96,max_iterations=8)
    masks['oblique']=np.roll(masks['oblique'],20,axis=1)
    _,b=fit_component_contours(points,matrices,masks,['front','left'],['oblique'],size=96,max_iterations=8)
    assert a['parameters']==b['parameters']
    assert a['views']['front']==b['views']['front']
    assert a['views']['oblique']!=b['views']['oblique']
    assert not b['accepted']
    assert np.array_equal(original,points)
    assert np.max(np.abs(a['parameters'][:3]))<=a['translation_limit']+1e-9
    assert .94<=a['parameters'][3]<=1.06


def test_identity_is_not_promoted_as_a_gain():
    points,matrices=observations();masks={r:envelope_mask(points,m,64) for r,m in matrices.items()}
    _,report=fit_component_contours(points,matrices,masks,['front','left'],['oblique'],size=64,max_iterations=3)
    assert report['parameters']==[0.,0.,0.,1.]
    assert not report['accepted']


@pytest.mark.parametrize('failure',['overlap','one_view','missing','empty'])
def test_registration_abstains_on_invalid_evidence(failure):
    points,matrices=observations();masks={r:envelope_mask(points,m,64) for r,m in matrices.items()};training=['front','left'];validation=['oblique']
    if failure=='overlap':validation=['front']
    if failure=='one_view':training=['front']
    if failure=='missing':del masks['oblique']
    if failure=='empty':masks['front'][:]=False
    with pytest.raises(ValueError):fit_component_contours(points,matrices,masks,training,validation,size=64)


def test_invalid_projection_and_transform_fail_closed():
    points,matrices=observations()
    with pytest.raises(ValueError):envelope_mask(points*np.nan,matrices['front'])
    bad=np.eye(4);bad[3,3]=-1
    with pytest.raises(ValueError):envelope_mask(points,bad)
    with pytest.raises(ValueError):transform_component(points,[0,0,0,-1])
