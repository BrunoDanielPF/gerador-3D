import numpy as np
import pytest
from app.component_sources import select_component_sources,infer_patch_components


def fixture():
    colors=np.array([[[.8,.5,.2]]*4,[[.82,.52,.22]]*4])
    weights=np.array([[1,.6,.5,.8],[.01,.7,.8,.7]])
    labels=np.array([[2,2,1,2],[1,2,1,2]])
    return [colors,weights,labels,np.array([2,2,1,2]),np.array([0,0,1,0]),np.ones(4,bool),np.array([False,False,False,True])]


def test_dominant_component_ignores_weak_conflicting_projection_and_protects_art():
    selected,report=select_component_sources(*fixture())
    assert selected.tolist()==[0,0,1,-1]
    assert report['selected_samples']==3


def test_strict_comparison_requires_two_matching_component_sources():
    selected,_=select_component_sources(*fixture(),minimum_support=2)
    assert selected.tolist()==[-1,1,1,-1]


def test_source_is_shared_across_a_patch_not_selected_per_pixel():
    args=fixture();args[2][:,:]=2;args[3][:]=2;args[4][:]=0;args[6][:]=False
    selected,_=select_component_sources(*args)
    assert len(np.unique(selected))==1


@pytest.mark.parametrize('failure',['ambiguous','unknown','invisible','disagreeing','ineligible'])
def test_abstain_without_confident_component_evidence(failure):
    args=fixture();args[5][:]=False;args[5][0]=True
    if failure=='ambiguous':args[1][1,0]=.8
    if failure=='unknown':args[3][0]=0
    if failure=='invisible':args[1][:,0]=0
    if failure=='disagreeing':args[2][1,0]=2;args[0][1,0]=[.1,.1,.8]
    if failure=='ineligible':args[5][:]=False
    assert not (select_component_sources(*args)[0]>=0).any()


def test_invalid_observations_fail_closed():
    args=fixture();args[1][0,0]=np.nan
    with pytest.raises(ValueError):select_component_sources(*args)


def test_component_inference_requires_independent_views_and_respects_patch_boundaries():
    weights=np.ones((2,4));classes=np.array([[2,2,1,1],[2,2,1,1]]);patches=np.array([0,0,1,1])
    target,_=infer_patch_components(weights,classes,patches)
    assert target.tolist()==[2,2,1,1]
    weights[1,:2]=0
    assert infer_patch_components(weights,classes,patches)[0].tolist()==[0,0,1,1]


def test_component_inference_abstains_on_balanced_conflicting_labels():
    target,_=infer_patch_components(np.ones((2,3)),np.array([[1,1,1],[2,2,2]]),np.zeros(3,int))
    assert not target.any()


def test_decision_reasons_account_for_each_eligible_sample_once():
    args=fixture();args[3][0]=0
    selected,report=select_component_sources(*args)
    assert sum(report['decision_counts'].values())==report['eligible_samples']==4
    assert report['decision_counts']['unknown_component']==1
    assert report['decision_counts']['protected']==1
    assert report['decision_counts']['selected']==int((selected>=0).sum())==2


def test_semantic_evidence_is_not_discarded_with_copy_protection():
    visibility=np.ones((2,2));labels=np.full((2,2),2);patches=np.zeros(2,int)
    target,_=infer_patch_components(visibility,labels,patches)
    # Dark rubber supports identity, but cannot supply replacement paint.
    paint_weights=np.zeros_like(visibility)
    selected,report=select_component_sources(np.full((2,2,3),.1),paint_weights,labels,target,patches,np.ones(2,bool),np.zeros(2,bool))
    assert target.tolist()==[2,2]
    assert selected.tolist()==[-1,-1]
    assert report['decision_counts']['insufficient_support']==2


def test_invalid_confidence_or_visibility_dimensions_rejected():
    with pytest.raises(ValueError):infer_patch_components(np.ones((2,2)),np.ones((2,2)),np.zeros(2),dominance=.3)
    args=fixture();args[1]=np.ones(4)
    with pytest.raises(ValueError):select_component_sources(*args)


def test_component_screen_requires_meaningful_independent_gain_and_preservation():
    from app.component_sources import assess_component_repair
    report=dict(edited_texels=63,protected_pixels_unchanged=True,unobserved_pixels_unchanged=True,source_unchanged=True,validation_roles=['back_left'],conditioning_views=['back','back_right'])
    surface={k:{str(i):dict(rgb_mae=.1,pixels=200) for i in range(8)} for k in ('control','neural')}
    regional={'control':{'back_left':dict(rgb_mae=.1,pixels=200)},'neural':{'back_left':dict(rgb_mae=.09,pixels=200)}}
    assert assess_component_repair(report,surface,regional)['accepted']
    regional['neural']['back_left']['rgb_mae']=.099
    assert not assess_component_repair(report,surface,regional)['accepted']
    regional['neural']['back_left']['rgb_mae']=.09
    surface['neural']['0']['rgb_mae']=.102
    assert not assess_component_repair(report,surface,regional)['accepted']
    surface['neural']['0']['rgb_mae']=.1
    report['conditioning_views'].append('back_left')
    assert not assess_component_repair(report,surface,regional)['accepted']


@pytest.mark.parametrize('failure',['preservation','noop','missing','nan'])
def test_component_screen_fails_closed(failure):
    from app.component_sources import assess_component_repair
    report=dict(edited_texels=1,protected_pixels_unchanged=True,unobserved_pixels_unchanged=True,source_unchanged=True,validation_roles=['back_left'],conditioning_views=['back'])
    surface={k:{str(i):dict(rgb_mae=.1,pixels=200) for i in range(8)} for k in ('control','neural')}
    regional={'control':{'back_left':dict(rgb_mae=.1,pixels=200)},'neural':{'back_left':dict(rgb_mae=.09,pixels=200)}}
    if failure=='preservation':report['protected_pixels_unchanged']=False
    if failure=='noop':report['edited_texels']=0
    if failure=='missing':regional['neural']={}
    if failure=='nan':regional['neural']['back_left']['rgb_mae']=float('nan')
    assert not assess_component_repair(report,surface,regional)['accepted']
