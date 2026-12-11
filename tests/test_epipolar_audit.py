import numpy as np
import pytest
from app.texturing import pose_matrix
from app.head_projection import project_pixels
from app.epipolar_audit import audit_pair


def test_exact_3d_correspondence_passes_and_vertical_mismatch_is_detected():
    eye=np.array([0.,0.,5.]);front=pose_matrix(eye,[0,0,0],(0,1,0),40)
    side=pose_matrix([5,0,0],[0,0,0],(0,1,0),40)
    point=[.1,.2,.3];a=project_pixels([point],front)[0];b=project_pixels([point],side)[0]
    good=audit_pair(front,eye,side,a,b)
    assert good['nominal_distance_pixels']<1e-8 and not good['uncertainty_boxes_conflict']
    bad=audit_pair(front,eye,side,a,b+[0,30])
    assert bad['uncertainty_boxes_conflict'] and bad['conservative_remaining_gap_pixels']>20


def test_uncertainty_boxes_admit_small_jitter_and_reject_wrong_eye():
    eye=np.array([0.,0.,5.]);front=pose_matrix(eye,[0,0,0],(0,1,0),40)
    side=pose_matrix([5,0,0],[0,0,0],(0,1,0),40)
    a=project_pixels([[0,0,0]],front)[0];b=project_pixels([[0,0,0]],side)[0]
    result=audit_pair(front,eye,side,a+[1,1],b+[-1,-1],2)
    assert not result['uncertainty_boxes_conflict']
    with pytest.raises(ValueError):audit_pair(front,eye+[1,0,0],side,a,b)


def test_uncertainty_interval_keeps_real_correspondences_for_oblique_cameras():
    rng=np.random.default_rng(42)
    eye=np.array([.3,.5,5.]);front=pose_matrix(eye,[0,.1,0],(0,1,0),40)
    side=pose_matrix([4.,.8,2.],[0,.1,0],(0,1,0),43)
    for point in rng.uniform(-.5,.5,(30,3)):
        a=project_pixels([point],front)[0];b=project_pixels([point],side)[0]
        result=audit_pair(front,eye,side,a+rng.uniform(-1.9,1.9,2),b+rng.uniform(-1.9,1.9,2),2)
        assert not result['uncertainty_boxes_conflict']
