import json
import zipfile
import numpy as np
import trimesh
import pytest
from PIL import Image,ImageDraw
from app.process_preview import ProcessJournal,reference_analysis,geometry_preview


def test_reused_previews_recover_copied_evidence_without_inventing_stage_execution(tmp_path):
    source=tmp_path/'source';target=tmp_path/'target'
    for folder in (source,target):
        (folder/'process').mkdir(parents=True)
        (folder/'process/contours-colors.png').write_bytes(b'edges')
        (folder/'process/volume.glb').write_bytes(b'volume')
    (source/'process.json').write_text(json.dumps(dict(events=[dict(stage='alignment',seconds=250,message='historical')],artifacts=[dict(file='../outside.glb',kind='model')])),encoding='utf-8')
    journal=ProcessJournal(target);journal.reuse_previews(source);journal.publish(100,'Packaged','export')
    data=json.loads((target/'process.json').read_text(encoding='utf-8'))
    assert {a['file'] for a in data['artifacts']}=={'process/contours-colors.png','process/volume.glb'}
    reused=[e for e in data['events'] if e.get('origin')=='reused']
    assert {e['stage'] for e in reused}=={'contours','geometry','alignment'}
    assert all('seconds' not in e and e['source_job']=='source' for e in reused)
    assert not any(e['stage']=='texture' for e in data['events'])
    with pytest.raises(ValueError,match='Unknown pipeline stage'):
        journal.publish(100,'Invalid','refinement')


def test_transient_progress_reader_lock_is_retried_without_disabling_refinement(tmp_path,monkeypatch):
    from pathlib import Path
    import app.process_preview as preview
    original=Path.replace;attempts=[]
    def locked(path,target):
        attempts.append(target)
        if len(attempts)<3:raise PermissionError('reader temporarily holds file')
        return original(path,target)
    monkeypatch.setattr(Path,'replace',locked);monkeypatch.setattr(preview.time,'sleep',lambda _:None)
    ProcessJournal(tmp_path).publish(79,'Analisando contornos','parts')
    assert json.loads((tmp_path/'progress.json').read_text(encoding='utf-8'))['progress']==79
    assert len(attempts)>=3 and not list(tmp_path.glob('*.tmp'))


def test_persistent_preview_lock_does_not_abort_processing_and_later_event_recovers(tmp_path,monkeypatch):
    from pathlib import Path
    import app.process_preview as preview
    original=Path.replace
    def locked(*_):raise PermissionError('sync lock')
    monkeypatch.setattr(Path,'replace',locked);monkeypatch.setattr(preview.time,'sleep',lambda _:None)
    journal=ProcessJournal(tmp_path);journal.publish(78,'Primeiro evento','parts')
    assert not list(tmp_path.glob('*.tmp'))
    monkeypatch.setattr(Path,'replace',original);journal.publish(79,'Segundo evento','parts')
    data=json.loads((tmp_path/'progress.json').read_text(encoding='utf-8'))
    assert len(data['process']['events'])==2 and data['progress']==79


def test_journal_never_advertises_missing_artifacts_and_retains_milestones(tmp_path):
    journal=ProcessJournal(tmp_path)
    with pytest.raises(FileNotFoundError):
        journal.publish(12,'Ausente','references',dict(file='missing.png',kind='image'))
    (tmp_path/'image.png').write_bytes(b'preview')
    artifact=dict(file='image.png',kind='image',label='Real')
    journal.publish(20,'Referências prontas','references',artifact)
    journal.publish(10,'Preparando volume','geometry',artifact)
    data=json.loads((tmp_path/'progress.json').read_text(encoding='utf-8'))
    assert data['progress']==20 and data['process']['stage']=='geometry'
    assert len(data['process']['artifacts'])==1 and len(data['process']['events'])==2
    journal.publish(100,'Concluído','export')
    assert json.loads((tmp_path/'process.json').read_text(encoding='utf-8'))['events'][-1]['message']=='Concluído'


def test_previews_show_observed_edges_and_actual_normalized_volume(tmp_path):
    references=tmp_path/'references';references.mkdir()
    for role in ('front','left','back','right'):
        image=Image.new('RGBA',(512,512));ImageDraw.Draw(image).rectangle((120,80,380,450),fill=(230,130,30,255))
        image.save(references/f'{role}.png')
    output=tmp_path/'process';reference_analysis(references,output)
    analysis=np.array(Image.open(output/'contours-colors.png'))
    # Downsampling blends thin contour pixels with the background.
    assert ((analysis[:,:,1]>analysis[:,:,0]*1.15)&(analysis[:,:,1]>100)).any()
    mesh=trimesh.creation.box([1,2,.5]);geometry_preview(mesh,output,2)
    draft=trimesh.load(output/'volume.glb',force='mesh')
    assert draft.bounds[0,1]==pytest.approx(0) and draft.extents.max()==pytest.approx(2)
    preview=Image.open(output/'volume-depth.png')
    assert preview.size==(1024,286) and len(preview.getcolors(1024*286))>20
    preview.save(references/'prepared-sheet.png')
    preview.convert('RGB').save(output/'source-masks.jpg')
    from app.mesh import package_asset
    package_asset(tmp_path)
    with zipfile.ZipFile(tmp_path/'godot-asset.zip') as archive:
        assert {'process/volume.glb','process/volume-depth.png','process/source-masks.jpg','references/prepared-sheet.png'}<=set(archive.namelist())
