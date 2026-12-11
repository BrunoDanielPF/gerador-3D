import numpy as np
import pytest
import trimesh
from app.neural_completion import calibrated_completion,assess_completion


def fixture():
    mesh=trimesh.creation.box();face=int(np.argmax(mesh.face_normals[:,2]));center=mesh.triangles_center[face]
    angles=np.arange(8)*np.pi/4
    points=np.vstack([center+np.column_stack([np.cos(angles),np.sin(angles),np.zeros(8)])*.002,center])
    normals=np.tile([0,0,1.],(9,1));colors=np.tile([.8,.7,.2],(9,1));colors[-1]=[.65,.42,.22]
    neural=np.tile([.6,.5,.1],(9,1));neural[-1]+=.04
    return mesh,points,normals,colors,neural,np.r_[np.ones(8,bool),False],np.r_[np.zeros(8,bool),True],np.full(9,face)


def test_same_edit_footprint_isolates_neural_variation_and_preserves_anchors():
    args=fixture();local,hybrid,filled,report=calibrated_completion(*args)
    assert filled.sum()==1
    np.testing.assert_allclose(local[-1],[.8,.7,.2])
    np.testing.assert_allclose(hybrid[-1],[.814,.714,.214])
    np.testing.assert_array_equal(hybrid[:-1],args[3][:-1])
    assert report['observed_unchanged'] and report['outside_eligible_unchanged']


@pytest.mark.parametrize('reason',['protected','observed','feature','disagreement','opposite','far','different_patch'])
def test_abstain_on_missing_support_or_protected_features(reason):
    args=list(fixture())
    if reason=='protected':args[6][-1]=False
    if reason=='observed':args[5][-1]=True
    if reason=='feature':args[4][-1]=[0,0,0]
    if reason=='disagreement':args[3][0]=[1,0,0]
    if reason=='opposite':args[2][-1]*=-1
    if reason=='far':args[1][-1,0]+=.2
    if reason=='different_patch':args[7][-1]=int(np.argmin(args[0].face_normals[:,2]))
    assert not calibrated_completion(*args)[2].any()


def test_fail_closed_on_invalid_samples_and_unbounded_parameters():
    args=list(fixture());args[4][0,0]=np.nan
    with pytest.raises(ValueError):calibrated_completion(*args)
    with pytest.raises(ValueError):calibrated_completion(*fixture(),strength=1)


def assessment_fixture():
    from copy import deepcopy
    report={k:True for k in ('observed_pixels_unchanged','protected_pixels_unchanged','outside_eligible_pixels_unchanged','source_unchanged')};report['edited_texels']=100
    before={r:dict(rgb_mae=.1) for r in ('front','left','right','back','front_left','front_right','back_left','back_right')}
    after={r:dict(rgb_mae=.098) for r in before}
    head={r:dict(valid=True,rgb_mae=.07,edge_chamfer_pixels=4,dark_feature_count=1,reference_dark_feature_count=1) for r in before}
    return report,dict(control=before,neural=after),dict(control=head,neural=deepcopy(head))


def test_completion_acceptance_only_offers_a_separate_candidate():
    result=assess_completion(*assessment_fixture())
    assert result['accepted'] and not result['applied_to_final_model']
    assert result['reserved_rgb_improvement']==pytest.approx(.02)


@pytest.mark.parametrize('failure',['protection','no_gain','one_view','head','missing','nan'])
def test_completion_gate_rejects_hidden_regressions(failure):
    report,surface,head=assessment_fixture()
    if failure=='protection':report['observed_pixels_unchanged']=False
    if failure=='no_gain':surface['neural']=surface['control']
    if failure=='one_view':surface['neural']['back']['rgb_mae']=.102
    if failure=='head':head['neural']['left']['dark_feature_count']=2
    if failure=='missing':del surface['neural']['back_left']
    if failure=='nan':head['neural']['front']['rgb_mae']=float('nan')
    assert not assess_completion(report,surface,head)['accepted']
