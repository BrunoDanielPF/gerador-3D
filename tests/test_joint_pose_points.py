import numpy as np
import pytest
from app.joint_pose_points import orbit_camera,propagated_views,joint_calibrate
from app.head_projection import project_pixels


def cameras():
    return {r:dict(position=p,target=[0.,0.,0.],fov=40) for r,p in dict(front=[0,0,4.],left=[4.,0,.3],right=[-4.,0,.3],front_left=[3.,0,3.],front_right=[-3.,0,3.],back=[0,0,-4.]).items()}


def observations():
    base=cameras();truth=propagated_views(base,np.array([.3,-.15,-.25,.2]));points=dict(eye_plus=[.4,.3,.7],eye_minus=[-.4,.3,.7],nose=[0.,.1,.9])
    tracks={label:[dict(role=r,pixel=project_pixels([point],truth[r]['matrix'])[0].tolist()) for r in ('front','left','right') if not (label=='eye_plus' and r=='right') and not (label=='eye_minus' and r=='left')] for label,point in points.items()}
    return base,tracks


def test_frontal_gauge_and_half_angle_propagation_preserve_fixed_reference():
    c=cameras();before=propagated_views(c,np.zeros(4));after=propagated_views(c,np.array([.5,.25,-.4,-.2]))
    assert np.allclose(after['front']['matrix'],before['front']['matrix'])
    assert np.allclose(after['back']['matrix'],before['back']['matrix'])
    _,expected=orbit_camera(c['front_left'],2,.75)
    assert np.allclose(after['front_left']['matrix'],expected)


def test_head_centered_orbit_keeps_head_center_in_the_same_image_location():
    c=dict(position=[4.,1.,1.],target=[0.,.5,0.],fov=40);center=np.array([0.,1.5,0.])
    _,before=orbit_camera(c,0,0,center);_,after=orbit_camera(c,6,4,center)
    assert np.allclose(project_pixels([center],before),project_pixels([center],after))


def test_joint_fit_uses_only_training_evidence_and_respects_bounds():
    c,tracks=observations();a=joint_calibrate(c,tracks,2.)
    assert a['optimizer_success'] and a['training_rms_after_pixels']<a['training_rms_before_pixels']
    assert max(abs(v) for v in a['parameters'])<=1
    assert np.max(np.abs(a['point_offsets_normalized']))<=1
    assert a['data_rank']<=a['unknowns'] and not a['validation_coordinates_used']
    c['front_left']=dict(position=[20,30,40],target=[1,2,3],fov=70)
    b=joint_calibrate(c,tracks,2.)
    assert a['parameters']==b['parameters'] and a['points']==b['points']


def test_reserved_points_or_contours_are_rejected_by_the_fit_interface():
    c,tracks=observations();tracks['nose'].append(dict(role='front_left',pixel=[200,200]))
    with pytest.raises(ValueError):joint_calibrate(c,tracks,2.)
    c,tracks=observations()
    with pytest.raises(ValueError):joint_calibrate(c,tracks,2.,dict(front_left=dict(points=[[0,0,0]],distance=np.zeros((512,512)))))


@pytest.mark.parametrize('invalid',['nan_pixel','outside','duplicate','nan_distance','empty_boundary'])
def test_invalid_training_evidence_cannot_create_a_calibration(invalid):
    c,tracks=observations();boundary=None
    if invalid=='nan_pixel':tracks['nose'][0]['pixel']=[np.nan,20]
    if invalid=='outside':tracks['nose'][0]['pixel']=[512,20]
    if invalid=='duplicate':tracks['nose'].append(tracks['nose'][0])
    if invalid=='nan_distance':boundary=dict(left=dict(points=np.zeros((2,3)),distance=np.full((512,512),np.nan)))
    if invalid=='empty_boundary':boundary=dict(left=dict(points=np.zeros((0,3)),distance=np.zeros((512,512))))
    with pytest.raises(ValueError):joint_calibrate(c,tracks,2.,boundary)


def test_missing_identities_and_invalid_camera_are_explicit_failures():
    c,tracks=observations()
    assert not joint_calibrate(c,dict(nose=tracks['nose']),2.)['accepted']
    with pytest.raises(ValueError):orbit_camera(dict(c['front'],fov=0),0,0)
    with pytest.raises(ValueError):propagated_views(c,[2,0,0,0])
