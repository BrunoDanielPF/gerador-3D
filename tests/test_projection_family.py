import numpy as np
from app.projection_family import parallel_camera,pair_constraint
from app.texturing import pose_matrix
from app.head_projection import project_pixels
from app.epipolar_audit import audit_pair


def test_general_constraint_agrees_with_perspective_audit():
    eye=np.array([.2,.4,5]);first=pose_matrix(eye,[0,0,0],(0,1,0),40)
    second=pose_matrix([5,.5,0],[0,0,0],(0,1,0),40)
    a=project_pixels([[.1,.2,.3]],first)[0];b=project_pixels([[.1,.2,.3]],second)[0]+[1,12]
    old=audit_pair(first,eye,second,a,b);new=pair_constraint(first,second,a,b)
    assert abs(old['nominal_distance_pixels']-new['nominal_gap_pixels'])<1e-8
    assert old['uncertainty_boxes_conflict']==new['uncertainty_boxes_conflict']


def test_parallel_pair_retains_true_points_and_uncertainty_boundary():
    first=parallel_camera(0);second=parallel_camera(90)
    a=project_pixels([[.1,.2,.3]],first)[0];b=project_pixels([[.1,.2,.3]],second)[0]
    assert pair_constraint(first,second,a,b)['nominal_gap_pixels']<1e-8
    assert not pair_constraint(first,second,a,b+[0,4])['uncertainty_boxes_conflict']
    assert pair_constraint(first,second,a,b+[0,5])['uncertainty_boxes_conflict']
