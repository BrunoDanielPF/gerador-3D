import copy,json
import numpy as np
import pytest
from PIL import Image
from app.head_quality import choose_head_repair,shape_mask_metrics,head_image_metrics
from app.head_repair import consensus_eye_cleanup


def test_head_paint_acceptance_rejects_erased_features_one_sided_gain_and_shape_changes():
    baseline={r:dict(valid=True,rgb_mae=.10,edge_chamfer_pixels=2,dark_feature_count=n,reference_dark_feature_count=n) for r,n in [('front',2),('left',1),('right',1),('front_left',1),('front_right',1)]}
    candidate=copy.deepcopy(baseline)
    for value in candidate.values():value.update(rgb_mae=.09,edge_chamfer_pixels=1.8)
    assert choose_head_repair(baseline,candidate)['accepted']
    erased=copy.deepcopy(candidate);erased['right']['dark_feature_count']=0
    assert not choose_head_repair(baseline,erased)['accepted']
    worse=copy.deepcopy(candidate);worse['front_left']['rgb_mae']=.104
    assert not choose_head_repair(baseline,worse)['accepted']
    assert not choose_head_repair(baseline,candidate,geometry_unchanged=False)['accepted']
    del candidate['front_left'];assert not choose_head_repair(baseline,candidate)['accepted']


def test_geometry_and_color_evidence_are_separate_and_empty_masks_abstain():
    mask=np.zeros((512,512),np.uint8);mask[100:200,100:200]=255
    assert shape_mask_metrics(mask,mask>128)['silhouette_iou']==1
    assert not shape_mask_metrics(mask,np.zeros_like(mask,bool))['valid']
    a=Image.new('RGB',(512,512),'orange');b=Image.new('RGB',(512,512),'blue')
    assert head_image_metrics(a,b,mask)['rgb_mae']>.2
    assert head_image_metrics(a,a,mask)['edge_chamfer_pixels']==0
    assert not head_image_metrics(a,b,np.zeros_like(mask))['valid']


def test_eye_cleanup_requires_two_conflicts_and_no_support_and_preserves_protected_points():
    class Region:
        def mask(self,points):return np.ones(len(points),bool)
    class Sampler:
        views=[(r,None,None,np.eye(4)) for r in ('front_left','front_right')]
        def observations(self,points,normals):
            for r,*_ in self.views:yield r,np.zeros((len(points),3)),np.ones(len(points)),np.ones(len(points))
    points=np.c_[np.r_[0,np.linspace(.002,.01,8),.1],np.zeros(10),np.zeros(10)];normals=np.tile([0,0,1.],(10,1));colors=np.tile([.8,.5,.2],(10,1));colors[0]=.05
    feature=dict(box=[253,253,258,258]);rendered={r:[feature] for r in ('front_left','front_right')};reference={r:[] for r in rendered}
    result,changed,report=consensus_eye_cleanup(points,normals,colors,Region(),Sampler(),reference,rendered)
    assert changed[0] and changed.sum()==1 and report['estimated_colors'];np.testing.assert_array_equal(result[1:],colors[1:])
    for ref,found,protected in [(dict(reference,front_left=[feature]),rendered,None),(reference,dict(rendered,front_left=[]),None),(reference,rendered,np.r_[True,np.zeros(9,bool)])]:
        result,changed,_=consensus_eye_cleanup(points,normals,colors,Region(),Sampler(),ref,found,protected)
        assert not changed.any();np.testing.assert_array_equal(result,colors)


def test_requested_head_cycle_requires_compatible_inputs():
    from app.models3d import Reconstruction
    assert not Reconstruction(asset_id='x').head_quality_cycle
    for settings in [dict(engine='triposr'),dict(engine='hunyuan-mv'),dict(engine='hunyuan-mv',segmented_head=True,coherent_parts=False)]:
        with pytest.raises(ValueError,match='cabeça'):Reconstruction(asset_id='x',head_quality_cycle=True,**settings)
    assert Reconstruction(asset_id='x',engine='hunyuan-mv',segmented_head=True,head_quality_cycle=True).head_quality_cycle


def test_cycle_integration_records_abstention_without_replacing_model(tmp_path,monkeypatch):
    import app.head_cycle as cycle
    (tmp_path/'model.glb').write_bytes(b'unchanged-control');report=dict(geometry={'status':'shape_review'},automatic_paint_acceptance=False,decision='Rejected')
    monkeypatch.setattr(cycle,'run_cycle',lambda *_:report)
    events=[];meta=cycle.integrate_head_cycle(tmp_path,{},lambda *args:events.append(args))
    assert not meta['head_quality_cycle']['applied_to_final_model'];assert meta['head_quality_cycle']['preview'] is None
    assert (tmp_path/'model.glb').read_bytes()==b'unchanged-control'
    assert json.loads((tmp_path/'quality-report.json').read_text(encoding='utf-8'))['head_quality_cycle']==report
    assert len(events)==2


def test_optional_evaluator_failure_preserves_the_export(tmp_path,monkeypatch):
    import app.head_cycle as cycle
    (tmp_path/'model.glb').write_bytes(b'valid-export')
    def unavailable(*_):raise RuntimeError('Optional masks unavailable')
    monkeypatch.setattr(cycle,'run_cycle',unavailable)
    meta=cycle.integrate_head_cycle(tmp_path,{})
    assert meta['head_quality_cycle']['geometry_status']=='evaluation_unavailable'
    assert not meta['head_quality_cycle']['paint_candidate_accepted']
    assert (tmp_path/'model.glb').read_bytes()==b'valid-export'
