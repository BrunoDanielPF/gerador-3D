from types import SimpleNamespace
import numpy as np
import pytest
from app.texturing import pose_matrix
from app.head_projection import project_pixels
from app.semantic_tracks import evaluate_track,register_head_projection,displacement_field,screen_shape_trial


def scene():
    point=np.array([.2,.3,.7])
    eyes=dict(front=[0,0,4],side=[4,0,1],oblique=[3,1,3])
    views={r:dict(matrix=pose_matrix(eye,[0,0,0],(0,1,0),40),position=eye) for r,eye in eyes.items()}
    observations={r:dict(role=r,pixel=project_pixels([point],v['matrix'])[0].tolist()) for r,v in views.items()}
    return point,views,observations


class Fitter:
    def __init__(self,point):
        self.point=point;self.mesh=SimpleNamespace(face_normals=np.array([[0,0,1]]));self.calls=[]
    def fit(self,observations,**kwargs):
        self.calls.append(observations)
        return dict(accepted=True,point=self.point.tolist(),face=0,errors=[dict(pixels=0)]*len(observations))
    def visibility(self,*args):return np.array([True])


def test_reserved_point_never_changes_the_trained_point_or_training_eligibility():
    point,views,o=scene();fitter=Fitter(point)
    train=[o['front'],o['side']];a=evaluate_track(views,train,[o['oblique']],fitter)
    bad=dict(o['oblique'],pixel=(np.asarray(o['oblique']['pixel'])+[30,20]).tolist())
    b=evaluate_track(views,train,[bad],fitter)
    assert a['geometry_eligible'] and not b['geometry_eligible']
    assert a['training_eligible'] and b['training_eligible']
    assert np.array_equal(a['free']['point'],b['free']['point'])
    assert all(v['role']!='oblique' for call in fitter.calls for v in call)


def test_occluded_surface_cannot_be_reported_as_validated_geometry():
    point,views,o=scene();fitter=Fitter(point);fitter.visibility=lambda *args:np.array([False])
    result=evaluate_track(views,[o['front'],o['side']],[o['oblique']],fitter)
    assert result['training_eligible'] and not result['geometry_eligible']


@pytest.mark.parametrize('invalid',['overlap','duplicate','missing','nan','outside'])
def test_invalid_annotation_contracts_are_rejected(invalid):
    _,views,o=scene();train=[o['front'],o['side']];held=[o['oblique']]
    if invalid=='overlap':held=[o['front']]
    if invalid=='duplicate':train=[o['front'],o['front']]
    if invalid=='missing':held=[]
    if invalid=='nan':held=[dict(o['oblique'],pixel=[np.nan,2])]
    if invalid=='outside':held=[dict(o['oblique'],pixel=[512,2])]
    with pytest.raises(ValueError):evaluate_track(views,train,held)


def test_silhouette_registration_respects_bounds_and_pixel_projection():
    yy,xx=np.mgrid[:512,:512]
    source=((xx-250)/35)**2+((yy-125)/50)**2<1
    target=((xx-256)/35)**2+((yy-121)/50)**2<1
    matrix=np.eye(4);registered,report=register_head_projection(matrix,source,target)
    assert report['iou_after']>report['iou_before']+.05 and not report['uses_landmarks']
    dx,dy,scale=report['parameters'];assert abs(dx)<=8 and abs(dy)<=8 and .94<=scale<=1.06
    point=np.array([[0.,0.,0.]])
    expected=(project_pixels(point,matrix)[0]-[256,121])*scale+[256,121]+[dx,dy]
    assert np.allclose(project_pixels(point,registered)[0],expected)


def test_empty_registration_inputs_cannot_create_a_camera_adjustment():
    with pytest.raises(ValueError):register_head_projection(np.eye(4),np.zeros((512,512)),np.ones((512,512)))


def test_shape_field_is_bounded_preserves_protected_points_and_rejects_duplicate_controls():
    points=np.array([[0.,0.,0.],[1,0,0],[0,1,0]])
    controls=np.array([[0.,0.,0.],[1,0,0]])
    targets=controls+np.array([[0,0,1],[0,0,-1]])
    field=displacement_field(points,controls,targets,.5,.03,np.array([1,1,0]),.5)
    assert np.linalg.norm(field,axis=1).max()<=.030000001 and np.array_equal(field[-1],[0,0,0])
    assert field[0,2]>0 and field[1,2]<0
    with pytest.raises(ValueError):displacement_field(points,[controls[0],controls[0]],targets,.5,.03)
    with pytest.raises(ValueError):displacement_field(points,controls,targets,.5,.03,weights=[1,2,0])
    with pytest.raises(ValueError):displacement_field(points,controls,targets,float('nan'),.03)


def test_shape_acceptance_requires_absolute_accuracy_multiple_views_and_local_contour():
    observations=[dict(role='left_oblique',before=6,after=4),dict(role='right_oblique',before=6,after=4)]
    assert screen_shape_trial(observations,True,True,True,True)['accepted']
    assert not screen_shape_trial(observations,True,False,True,True)['accepted']
    assert not screen_shape_trial(observations,True,True,True,False)['accepted']
    assert not screen_shape_trial(observations[:1],True,True,True,True)['accepted']
    bad=[dict(role='left_oblique',before=50,after=10),dict(role='right_oblique',before=50,after=10)]
    assert not screen_shape_trial(bad,True,True,True,True)['accepted']
