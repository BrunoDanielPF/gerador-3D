from types import SimpleNamespace
import numpy as np
import pytest
from app.facial_tracks import associate_feature,observed_feature_cleanup


class Fitter:
    def __init__(self):
        self.views={'held':dict(matrix=np.eye(4))};self.mesh=SimpleNamespace(face_normals=np.array([[0,0,1]]));self.observations=[]
    def fit(self,observations,**kwargs):
        self.observations.append(observations)
        score=observations[0]['pixel'][0]
        return dict(accepted=True,point=[0,0,0],face=0,errors=[dict(pixels=score)]*2)
    def visibility(self,*args):return np.array([True])


def candidates():
    return dict(front=[dict(center=[0,0]),dict(center=[3,0])],side=[dict(center=[0,0])],held=[dict(center=[255.5,255.5])])


def test_training_association_is_independent_of_heldout_marks():
    fitter=Fitter();data=candidates();a=associate_feature(fitter,data,['front','side'],'held')
    data['held'][0]['center']=[200,200];b=associate_feature(fitter,data,['front','side'],'held')
    assert a['accepted'] and not b['accepted']
    assert a['point']==b['point'] and a['training_indices']==b['training_indices']==[0,0]
    assert all(o['role']!='held' for trial in fitter.observations for o in trial)


def test_ambiguous_training_and_heldout_associations_abstain():
    data=candidates();data['front'][1]['center']=[1,0]
    assert not associate_feature(Fitter(),data,['front','side'],'held')['accepted']
    data=candidates();data['held'].append(dict(center=[256,256]))
    assert not associate_feature(Fitter(),data,['front','side'],'held')['accepted']


def test_missing_or_occluded_track_cannot_drive_paint():
    data=candidates();data['side']=[]
    assert not associate_feature(Fitter(),data,['front','side'],'held')['accepted']
    fitter=Fitter();fitter.visibility=lambda *args:np.array([False])
    assert not associate_feature(fitter,candidates(),['front','side'],'held')['accepted']
    with pytest.raises(ValueError):associate_feature(fitter,candidates(),['front','side'],'side')


def paint_evidence():
    colors=np.full((3,3),.1);samples=np.array([[[.7,.5,.3]]*3,[[.72,.52,.32]]*3]);weights=np.ones((2,3));empty=np.zeros((2,3),bool)
    return [colors,samples,weights,empty.copy(),empty.copy(),np.ones((2,3),bool),np.ones(3,bool)]


def test_cleanup_copies_observed_color_and_preserves_expected_eye_and_muzzle():
    args=paint_evidence();original=args[0].copy();args[3][0,0]=True;args[4][1,1]=True
    result,changed,report=observed_feature_cleanup(*args)
    assert changed.tolist()==[False,False,True]
    assert np.array_equal(result[:2],original[:2])
    assert np.array_equal(result[2],args[1][0,2])
    assert np.array_equal(args[0],original)
    assert report['estimated_colors'] is False


@pytest.mark.parametrize('failure',['one_source','dark_observation','color_disagreement','not_eye_like','protected','unknown_shadow'])
def test_cleanup_abstains_when_removal_is_not_supported(failure):
    args=paint_evidence()
    if failure=='one_source':args[2][1]=0
    if failure=='dark_observation':args[1][1]=.1
    if failure=='color_disagreement':args[1][1]=[.9,.8,.7]
    if failure=='not_eye_like':args[5][:]=False
    if failure=='protected':args[6][:]=False
    if failure=='unknown_shadow':args[1][1]=.35
    result,changed,_=observed_feature_cleanup(*args)
    assert not changed.any() and np.array_equal(result,args[0])


def test_nonfinite_paint_evidence_rejected():
    args=paint_evidence();args[2][0,0]=np.nan
    with pytest.raises(ValueError):observed_feature_cleanup(*args)


def test_invalid_track_coordinates_abstain_and_cleanup_reasons_are_complete():
    data=candidates();data['front'][0]['center']=[np.nan,1]
    assert not associate_feature(Fitter(),data,['front','side'],'held')['accepted']
    args=paint_evidence();args[2][1,0]=0;args[1][1,1]=.1;args[1][1,2]=[.9,.8,.7]
    _,changed,report=observed_feature_cleanup(*args)
    assert not changed.any()
    assert report['decision_counts']==dict(insufficient_light_views=2,contradicting_observation=0,color_disagreement=1,selected=0)
    assert sum(report['decision_counts'].values())==report['suspected_samples']
