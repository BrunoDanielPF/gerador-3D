import numpy as np
from app.structure import fit_wheels,project_points,wheel_ring,regular_wheel
from app.texturing import pose_matrix

def test_wheel_fit_reproduces_observations_and_keeps_circular_symmetric_wheels():
    matrix=pose_matrix([3,1,3],[0,.8,0],(0,1,0));expected=np.array([.66,.5,-.55,.28,.24,.18]);targets=[]
    for rear in (False,True):
        ring=project_points(wheel_ring(expected,rear),matrix,1024)
        center=project_points([[expected[0]+expected[5]/2,expected[3],expected[2] if rear else expected[1]]],matrix,1024)[0]
        targets.append(np.r_[center,np.ptp(ring,axis=0)/2])
    actual,report=fit_wheels(matrix,1024,np.array(targets))
    assert report['rms_pixels']<.01
    # One perspective cannot recover unique absolute depth/scale from these bounds.
    # Validate the observable reprojection and the mechanical constraints instead.
    for rear in (False,True):
        for side in (-1,1):
            mesh=regular_wheel(actual,rear,side)
            assert mesh.is_watertight
            assert np.allclose(mesh.centroid,[side*actual[0],actual[3],actual[2] if rear else actual[1]])
            assert np.isclose(mesh.extents[1],2*actual[4])
