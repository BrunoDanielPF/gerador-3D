import numpy as np
import pytest
from app.region_bundle import accessory_candidate,deduplicate_parts,compose_head_bundle


def test_component_selection_uses_head_relative_context_and_rejects_ambiguity():
    head=[100,100,200,200]
    assert accessory_candidate(dict(label='an ear',box=[85,90,115,130],score=.5),head)['kind']=='ear'
    assert accessory_candidate(dict(label='a hat',box=[70,60,230,120],score=.5),head)['kind']=='hat'
    assert accessory_candidate(dict(label='a hat',box=[70,260,230,320],score=.9),head) is None
    assert accessory_candidate(dict(label='hat ear',box=[90,90,115,130],score=.9),head) is None
    assert accessory_candidate(dict(label='an ear',box=[1,1,500,500],score=.99),head) is None


def test_deduplication_keeps_two_different_ears_and_drops_repeated_box():
    items=[dict(kind='ear',box=[0,0,10,10],score=.9),dict(kind='ear',box=[1,1,10,10],score=.8),dict(kind='ear',box=[20,0,30,10],score=.7)]
    assert len(deduplicate_parts(items))==2


def test_bundle_restores_components_without_erasing_core_or_inventing_foreground():
    core=np.zeros((32,32),bool);core[12:25,10:23]=True;ear=np.zeros_like(core);ear[7:15,5:12]=True;fruit=np.zeros_like(core);fruit[2:8,14:20]=True;alpha=np.zeros((32,32),np.uint8);alpha[1:30,4:28]=255
    bundle,report=compose_head_bundle(core,[dict(kind='ear',mask=ear),dict(kind='fruit',mask=fruit)],alpha)
    assert report['accepted'] and report['bundle_pixels']>report['core_pixels']
    assert bundle[core].all() and not bundle[alpha==0].any()
    assert report['components'][1]['core_coverage']==0


def test_missing_required_segmentation_prevents_complete_bundle_label():
    core=np.ones((32,32),bool)
    _,report=compose_head_bundle(core,[dict(kind='hat',mask=None)],np.full((32,32),255))
    assert not report['accepted'] and report['missing_segmentations']==['hat']
    _,report=compose_head_bundle(core,[dict(kind='scarf',mask=None)],np.full((32,32),255))
    assert report['accepted']


def test_invalid_mask_shape_is_not_silently_broadcast():
    with pytest.raises(ValueError):compose_head_bundle(np.ones((32,32)),[],np.ones((4,4)))
    with pytest.raises(ValueError):compose_head_bundle(np.ones((32,32)),[dict(kind='ear',mask=np.ones((1,32)))],np.full((32,32),255))


def test_presence_check_rejects_a_smooth_head_that_omits_accessories():
    from app.region_bundle import component_presence
    head=np.zeros((64,64),bool);head[25:55,10:55]=True
    components=[dict(kind='fruit',box=[24,4,40,20],accepted=True),dict(kind='ear',box=[4,16,16,28],accepted=True),dict(kind='scarf',box=[20,50,40,63],accepted=True)]
    missing=component_presence(head,components)
    assert missing['total']==2 and missing['covered']==0
    complete=head.copy();complete[4:20,24:40]=True;complete[16:28,4:16]=True
    assert component_presence(complete,components)['coverage']==1
    assert component_presence(head,[])['coverage'] is None


def test_support_gate_requires_two_observed_views_and_preserved_components():
    from app.region_bundle import screen_component_support
    assert not screen_component_support([])['accepted']
    assert not screen_component_support([dict(total=10,covered=10),dict(total=0,covered=0)])['accepted']
    assert not screen_component_support([dict(total=2,covered=2),dict(total=2,covered=1)])['accepted']
    result=screen_component_support([dict(total=2,covered=2),dict(total=2,covered=2)])
    assert result['accepted'] and not result['semantic_approval']


@pytest.mark.parametrize('failure',[None,'intent','source','mask_drift','input_drift','role'])
def test_bundle_loading_requires_matching_intent_and_immutable_inputs(tmp_path,failure):
    import json,hashlib
    from PIL import Image
    from app.region_bundle import load_bundle_case
    folder=tmp_path/'bundles';case=folder/'test';(case/'masks').mkdir(parents=True);source=tmp_path/'ref.png';source.write_bytes(b'original');mask=case/'masks/front.png';Image.fromarray(np.full((16,16),255,np.uint8)).save(mask)
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    manifest=dict(status='completed',source_unchanged=True,bundle_intent=['head_core','ear','hat','fruit'],source_sha256={'ref.png':sha(source)})
    report=dict(source='model-id',views={'front':dict(accepted=True,mask_sha256=sha(mask))})
    if failure=='intent':manifest['bundle_intent']=['face_core']
    if failure=='source':report['source']='another-model'
    if failure=='mask_drift':Image.fromarray(np.zeros((16,16),np.uint8)).save(mask)
    if failure=='input_drift':source.write_bytes(b'changed')
    if failure=='role':report['views']={'../escape':dict(accepted=True,mask_sha256=sha(mask))}
    (folder/'manifest.json').write_text(json.dumps(manifest),encoding='utf-8');(case/'report.json').write_text(json.dumps(report),encoding='utf-8')
    if failure:
        with pytest.raises(ValueError):load_bundle_case(folder,'test','model-id',tmp_path)
    else:
        masks,_=load_bundle_case(folder,'test','model-id',tmp_path)
        assert set(masks)=={'front'} and masks['front'].shape==(16,16)
