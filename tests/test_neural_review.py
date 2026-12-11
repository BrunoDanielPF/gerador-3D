import json
from types import SimpleNamespace
import numpy as np
from scripts import attach_neural_paint_review as review


def test_attaching_diagnostics_preserves_unicode_and_final_model(tmp_path,monkeypatch):
    job=tmp_path/'job';experiment=tmp_path/'experiment';job.mkdir();experiment.mkdir()
    def write(path,value):path.write_text(json.dumps(value,ensure_ascii=False),encoding='utf-8')
    label='Capivara · revisão e referências'
    write(job/'metadata.json',dict(review_asset=True,geometry_reused_from='source',lods=[dict(file='model.glb')]))
    write(job/'process.json',dict(artifacts=[dict(label=label)],events=[]))
    write(job/'job.json',dict(name=label,metadata=dict(description=label)))
    (job/'model.glb').write_bytes(b'preserved GLB')
    write(experiment/'report.json',dict(source='source',neural_inference_completed=True))
    write(experiment/'evaluation.json',dict(face_screen=dict(accepted=False)))
    for name in ('candidate.glb','controls.jpg','comparison.jpg','head-comparison.jpg'):(experiment/name).write_bytes(b'diagnostic')
    mesh=SimpleNamespace(vertices=np.zeros((3,3)),faces=np.array([[0,1,2]]),visual=SimpleNamespace(uv=np.zeros((3,2))))
    monkeypatch.setattr(review,'load_paint_mesh',lambda _:mesh)
    monkeypatch.setattr('sys.argv',['attach',str(job),'--experiment',str(experiment),'--tag','test'])
    review.main()
    result=json.loads((job/'job.json').read_text(encoding='utf-8'))
    assert result['name']==label and result['metadata']['description']==label
    assert result['process']['artifacts'][0]['label']==label
    assert 'não substitui' in result['process']['artifacts'][-1]['description']
    assert (job/'model.glb').read_bytes()==b'preserved GLB'
