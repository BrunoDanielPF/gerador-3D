"""Expose a completed paint experiment as diagnostics in an isolated review."""
import argparse,hashlib,json,re,shutil,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np
from app.asset_attributes import load_paint_mesh
from app.model_job_state import atomic_job_json


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('job',type=Path);p.add_argument('--experiment',type=Path,required=True);p.add_argument('--tag',required=True);args=p.parse_args()
    if not re.fullmatch('[a-z0-9-]+',args.tag):raise ValueError('Invalid diagnostic tag.')
    folder=args.job;report=json.loads((args.experiment/'report.json').read_text(encoding='utf-8'));meta=json.loads((folder/'metadata.json').read_text(encoding='utf-8'))
    evaluation=json.loads((args.experiment/'evaluation.json').read_text(encoding='utf-8'))
    if not meta.get('review_asset') or meta.get('geometry_reused_from')!=report['source'] or not report['neural_inference_completed']:
        raise ValueError('A completed experiment and a matching isolated review are required.')
    a=load_paint_mesh(folder/'model.glb');b=load_paint_mesh(args.experiment/'candidate.glb')
    if not all(np.array_equal(x,y) for x,y in [(a.vertices,b.vertices),(a.faces,b.faces),(a.visual.uv,b.visual.uv)]):raise ValueError('Geometry/UV mismatch.')
    hashes={lod['file']:hashlib.sha256((folder/lod['file']).read_bytes()).hexdigest() for lod in meta['lods']}
    target=folder/'diagnostics'/f'neural-paint-{args.tag}';target.mkdir(parents=True,exist_ok=False)
    for name in ('candidate.glb','report.json','evaluation.json','controls.jpg','comparison.jpg','head-comparison.jpg'):shutil.copyfile(args.experiment/name,target/name)
    status='candidato experimental' if evaluation.get('completion_screen',evaluation['face_screen'])['accepted'] else 'ensaio recusado'
    process=json.loads((folder/'process.json').read_text(encoding='utf-8'));prefix=f'diagnostics/neural-paint-{args.tag}'
    label_prefix='Composição protegida' if report.get('paint_method') else 'Pintura neural'
    artifacts=[('candidate.glb','model',f'{label_prefix} {args.tag} · {status}'),('head-comparison.jpg','image',f'Rosto · {label_prefix.lower()} {args.tag}'),('comparison.jpg','image',f'Comparação · {label_prefix.lower()} {args.tag}')]
    frozen=ROOT/'data/models'/report['source']/'model.glb'
    if frozen.is_file() and report.get('source_sha256')==hashlib.sha256(frozen.read_bytes()).hexdigest():
        shutil.copyfile(frozen,target/'control.glb');artifacts.insert(0,('control.glb','model',f'Controle congelado · {args.tag}'))
    for name,kind,label in [('edit-regions.glb','model',f'Áreas protegidas e estimadas · {args.tag}'),('edit-mask.png','image',f'Máscara de edição · {args.tag}')]:
        if (args.experiment/name).exists():shutil.copyfile(args.experiment/name,target/name);artifacts.append((name,kind,label))
    for name,kind,label in artifacts:
        process['artifacts'].append(dict(file=f'{prefix}/{name}',kind=kind,stage='texture',label=label,description=f'Experimento separado: {status}. Forma/UV preservadas; não substitui o modelo principal.'))
    process['events'].append(dict(stage='texture',origin='posthoc',message=f'Pintura neural {args.tag}: {status}; modelo principal preservado.'))
    job=json.loads((folder/'job.json').read_text(encoding='utf-8'));job['process']=process
    atomic_job_json(folder/'process.json',process);atomic_job_json(folder/'job.json',job)
    if not all(hashlib.sha256((folder/name).read_bytes()).hexdigest()==digest for name,digest in hashes.items()):raise RuntimeError('Final GLBs changed unexpectedly.')
    print('Paint diagnostics attached; final GLBs unchanged.')


if __name__=='__main__':main()
