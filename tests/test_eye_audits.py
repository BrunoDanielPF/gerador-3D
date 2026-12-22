import sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from audit_eye_shared import shared
from audit_eye_ablation import stroke


def test_joint_point_requires_first_surface():
    front=np.zeros((512,512,4))
    front[255,255]=[-1/512,1/512,0,1]
    side=front.copy()
    args=(np.eye(4),[255,255],[255,255],1)
    assert shared(front,side,*args)['worst_px']==0
    side[255,255,2]=.03
    assert shared(front,side,*args) is None
    side[255,255]=0
    assert shared(front,side,*args) is None


def test_stroke_rejects_distant_and_vertical():
    img=np.ones((512,512,4))
    img[80:82,45:55,:3]=0
    img[75:85,100:102,:3]=0
    assert stroke(img,[50,80]).sum()==20
    assert stroke(img,[80,80]) is None
    assert stroke(img,[100,80]) is None


def test_triangulate_orthogonal_views():
    from audit_eye_deform import triangulate, pixel
    cameras=[np.eye(4),np.eye(4)[[2,1,0,3]]]
    point=np.array([.32,-.25,.17])
    recovered,error=triangulate(np.zeros(3),cameras,[pixel(m,point) for m in cameras])
    np.testing.assert_allclose(recovered,point)
    assert error<1e-6


def test_displacement_keeps_duplicate_vertices_coincident():
    from audit_eye_deform import deform
    verts=np.array([[0.,0,0],[0.,0,0],[1.,0,0]])
    np.testing.assert_array_equal(deform(verts,[],.1),verts)
    result=deform(verts,[(verts[0],verts[2])],.1)
    np.testing.assert_array_equal(result[0],result[1])
    assert 0<result[0,0]<.2


def test_ray_depth_and_reversed_winding():
    from app.eye_visibility import gap
    import pytest
    tri=np.array([[[-1.,-1.,0.],[1.,-1.,0.],[0.,1.,0.]]])
    origin=np.array([0.,0.,2.])
    assert gap(tri,origin,np.zeros(3))==0
    layers=np.concatenate((tri,tri[:,::-1]+[0,0,.25]))
    assert gap(layers,origin,np.zeros(3))==.25
    with pytest.raises(ValueError):
        gap(tri,origin,np.array([5.,0.,0.]))


def test_ray_selection_skips_occluded_candidate():
    from app.eye_visibility import shared_rays
    from app.texturing import pose_matrix
    front=np.zeros((512,512,4))
    front[255,255]=[0,0,0,1]
    front[255,256]=[.4,0,0,1]
    plane=np.array([[-2.,-2.,0],[2.,-2.,0],[0.,2.,0]])
    blocker=plane*.04+[.5,0,1]
    matrices=[pose_matrix([0,0,2],[0,0,0],(0,1,0)),
              pose_matrix([1,0,2],[0,0,0],(0,1,0))]
    result=shared_rays(front,matrices,[[255.5,255.5]]*2,np.array([plane,blocker]),4.)
    assert result['skipped']==1 and result['front']==[256,255]


def test_bilateral_order_and_fit_abstention():
    from audit_landmark_identity import check_order,review
    ref={'nostril_minus_x':[12,6],'nostril_plus_x':[25,7]}
    assert not check_order(ref,ref)
    swapped={'nostril_minus_x':[25,6],'nostril_plus_x':[12,7]}
    assert check_order(swapped,ref)[0][-1]=='inverted'
    del swapped['nostril_plus_x']
    assert not check_order(swapped,ref)
    track=dict(hit=dict(worst_px=60),diagonals=dict(left=dict(status='measurable',error=.1)))
    assert review({'cat':dict(tracks={'nose':track})},2)['counts']=={'inconsistent_fit':1}
