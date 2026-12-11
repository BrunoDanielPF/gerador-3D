import numpy as np
import pytest
from app.stage_quality import silhouette_metrics,geometric_difference,shared_appearance_mask,appearance_metrics,macro_metrics


def passes():
    a=np.zeros((32,32,4));a[3:29,3:29,3]=1
    n=np.zeros_like(a);n[:,:,2]=1;n[:,:,3]=a[:,:,3]
    return a,n


def test_shape_metric_detects_reduction_loss_without_color_comparison():
    a=np.zeros((64,64),bool);a[12:52,20:44]=True;b=a.copy();b[12:16]=False
    perfect=silhouette_metrics(a,a);loss=silhouette_metrics(a,b)
    assert perfect['iou']==1 and perfect['contour_pixels']==0
    assert loss['iou']<1 and loss['contour_pixels']>0
    assert silhouette_metrics(a,np.zeros_like(a))['contour_pixels'] is None


def test_thin_proxy_detects_missing_appendage_with_reported_coverage():
    a=np.zeros((96,96),bool);a[15:85,45:47]=True;b=np.zeros_like(a)
    b[15:85,45:46]=True
    assert silhouette_metrics(a,a)['thin_recall']==1
    b[:]=False;b[30:80,65:80]=True
    r=silhouette_metrics(a,b)
    assert r['thin_samples']>=20 and r['thin_recall']==0


def test_position_deviation_and_normal_change_have_separate_units():
    a,n=passes();b=a.copy();b[:,:,0]+=.002;m=n.copy();m[:,:,2]=0;m[:,:,0]=1
    r=geometric_difference(a,b,n,m,2)
    assert r['mean_distance_m']==pytest.approx(.002)
    assert r['p95_distance_m']==pytest.approx(.002)
    assert r['mean_distance_relative']==pytest.approx(.001)
    assert r['mean_geometric_normal_angle_degrees']==pytest.approx(90)
    b[:,:,0]+=.02
    assert geometric_difference(a,b,n,m,2)['mean_geometric_normal_angle_degrees'] is None


def test_common_appearance_mask_excludes_missing_or_different_surface():
    a,_=passes();b=a.copy();c=a.copy();c[10:15,10:15,0]=.1
    mask,coverage=shared_appearance_mask(a,[a,b,c],2)
    assert not mask[10:15,10:15].any()
    assert coverage['stable_surface_pixels']<coverage['shared_interior_pixels']
    assert 0<coverage['fraction_of_reference']<1


def test_appearance_metric_ignores_unobserved_background_and_uses_same_pixels():
    a,_=passes();a[:,:,:3]=.3;b=a.copy();b[:,:,:3]+=.1
    mask,_=shared_appearance_mask(a,[a,a],2)
    b[~mask,:3]=1
    r=appearance_metrics(a,b,mask)
    assert r['rgb_mae']==pytest.approx(.1) and r['pixels']==int(mask.sum())
    assert appearance_metrics(a,b,np.zeros(mask.shape,bool))['rgb_mae'] is None


def test_missing_evidence_is_not_averaged_as_zero():
    r=macro_metrics([dict(valid=True,iou=.8,rgb_mae=.1),dict(valid=True,iou=.6,rgb_mae=None),dict(valid=False,iou=0,rgb_mae=0)])
    assert r['iou']==pytest.approx(.7) and r['iou_views']==2
    assert r['rgb_mae']==pytest.approx(.1) and r['rgb_mae_views']==1
    assert r['mean_distance_m'] is None


def test_regional_geometry_measurement_does_not_hide_a_local_loss_in_body_average():
    a,n=passes();b=a.copy();b[8:24,8:24,0]=.004;region=np.zeros((32,32),bool);region[8:24,8:24]=True
    whole=geometric_difference(a,b,n,n,2)
    local=geometric_difference(a,b,n,n,2,region_mask=region)
    assert local['mean_distance_m']==pytest.approx(.004)
    assert local['mean_distance_m']>whole['mean_distance_m']
    with pytest.raises(ValueError):geometric_difference(a,b,n,n,2,region_mask=region[:5])


@pytest.mark.parametrize('failure',['shape','range','nan','extent'])
def test_invalid_measurements_fail_instead_of_reporting_a_gain(failure):
    a,n=passes()
    with pytest.raises(ValueError):
        if failure=='shape':silhouette_metrics(a[:,:,3],a[:10,:,3])
        if failure=='range':appearance_metrics(a,a*255,a[:,:,3]>.5)
        if failure=='nan':geometric_difference(a*np.nan,a,n,n,2)
        if failure=='extent':geometric_difference(a,a,n,n,0)


def test_shared_reframe_never_reads_reserved_reference_masks(monkeypatch):
    import trimesh
    from PIL import Image
    from scripts import benchmark_stage_quality as script
    calls=[]
    class ReferenceMap(dict):
        def __getitem__(self,key):
            assert key in script.TRAINING
            calls.append(key);return super().__getitem__(key)
    a=np.zeros((96,96,4));a[20:76,20:76,3]=1
    class Renderer:
        def __init__(self,*args,**kwargs):pass
        def render(self,*args):return a
        def close(self):pass
    monkeypatch.setattr(script,'SurfaceRenderer',Renderer)
    refs=ReferenceMap({r:Image.fromarray(np.uint8(a*255)) for r in script.TRAINING})
    _,report=script.shared_reframe(trimesh.creation.box(),{r:np.eye(4) for r in script.TRAINING},refs,1,max_evaluations=50)
    assert set(calls)==set(script.TRAINING)
    assert report['parameters']==[0.,0.,0.,1.]


@pytest.mark.parametrize('failure',[None,'partial','input_drift','code_drift','wrong_case'])
def test_report_curation_requires_completed_unchanged_evidence(tmp_path,monkeypatch,failure):
    import json,hashlib
    from scripts import report_stage_quality as script
    monkeypatch.setattr(script,'ROOT',tmp_path)
    asset=tmp_path/'asset';asset.write_text('frozen',encoding='utf-8');code=tmp_path/'code.py';code.write_text('version1',encoding='utf-8')
    digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    manifest=dict(status='completed',code_sha256={'code.py':digest(code)})
    reports={k:dict(status='completed',source=v,source_assets_unchanged=True,protocols={'fixed':{},'shared_reframed':{}},input_sha256={'asset':digest(asset)}) for k,v in script.CASES.items()}
    if failure=='partial':manifest['status']='running'
    if failure=='input_drift':asset.write_text('changed',encoding='utf-8')
    if failure=='code_drift':code.write_text('version2',encoding='utf-8')
    if failure=='wrong_case':reports['cat']['source']='another-model'
    (tmp_path/'manifest.json').write_text(json.dumps(manifest),encoding='utf-8');(tmp_path/'summary.json').write_text(json.dumps(reports),encoding='utf-8')
    if failure:
        with pytest.raises(ValueError):script.validate_experiment(tmp_path)
    else:
        _,result=script.validate_experiment(tmp_path)
        assert set(result)==set(script.CASES)


def test_topology_audit_distinguishes_contact_edges_from_open_holes():
    import trimesh
    from scripts.report_stage_quality import exact_weld_topology
    first=trimesh.creation.box();second=first.copy();second.apply_translation([1,1,0])
    contact=exact_weld_topology(trimesh.util.concatenate([first,second]))
    assert not contact['closed_manifold'] and contact['nonmanifold_edges']>0 and contact['boundary_edges']==0
    triangle=trimesh.Trimesh([[0,0,0],[1,0,0],[0,1,0]],[[0,1,2]],process=False)
    hole=exact_weld_topology(triangle)
    assert hole['boundary_edges']==3 and hole['nonmanifold_edges']==0
