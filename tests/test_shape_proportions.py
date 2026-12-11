from copy import deepcopy
import numpy as np
import pytest
from app.shape_proportions import assess_scale_candidate,head_band_error


def test_measure_distinguishes_widening_from_translation():
    ref=np.zeros((100,100),bool);ref[20:80,30:70]=True
    wide=np.zeros_like(ref);wide[20:80,25:75]=True
    moved=np.roll(ref,5,axis=1)
    identical=head_band_error(ref,ref,ref)
    assert identical['valid'] and identical['boundary_error_pixels']==0
    assert head_band_error(ref,wide,ref)['projected_width_ratio']>1.2
    translated=head_band_error(ref,moved,ref)
    assert translated['projected_width_ratio']==1
    assert translated['boundary_error_pixels']==5


def test_abstain_when_empty_or_hidden():
    ref=np.zeros((100,100),np.uint8);ref[20:80,30:70]=255
    assert not head_band_error(ref,ref,np.zeros_like(ref))['valid']
    assert not head_band_error(ref,np.zeros_like(ref),ref)['valid']
    with pytest.raises(ValueError):head_band_error(ref,ref[:20],ref)


def report():
    views={r:dict(silhouette_iou=.9,head=dict(valid=True,boundary_error_pixels=10)) for r in ('front','left','back','right')}
    original=dict(closed=True,wall_seconds=100,views=views);shared=deepcopy(original)
    for v in shared['views'].values():v['head']['boundary_error_pixels']=8
    return dict(source_assets_unchanged=True,variants=dict(original=original,shared=shared))


def test_accept_only_separate_geometry_preview():
    result=assess_scale_candidate(report())
    assert result['geometry_preview_accepted']
    assert not result['applied_to_final_model']
    assert result['head_boundary_improvement']==pytest.approx(.2)


@pytest.mark.parametrize('failure',['view','head','missing','open','runtime','source','nan'])
def test_local_gain_cannot_hide_regression_or_missing_evidence(failure):
    data=report();candidate=data['variants']['shared']
    if failure=='view':candidate['views']['right']['silhouette_iou']=.88
    if failure=='head':candidate['views']['right']['head']['boundary_error_pixels']=11
    if failure=='missing':
        for r in ('left','right'):candidate['views'][r]['head']['valid']=False
    if failure=='open':candidate['closed']=False
    if failure=='runtime':candidate['wall_seconds']=151
    if failure=='source':data['source_assets_unchanged']=False
    if failure=='nan':candidate['views']['front']['silhouette_iou']=float('nan')
    assert not assess_scale_candidate(data)['geometry_preview_accepted']
