"""Expose an accepted gray geometry pair in a matching isolated browser review."""
import argparse,hashlib,json,shutil,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
from app.model_job_state import atomic_job_json
from app.shape_proportions import assess_scale_candidate


def attach(folder,experiment):
    folder,experiment=Path(folder),Path(experiment)
    meta=json.loads((folder/'metadata.json').read_text(encoding='utf-8'))
    report=json.loads((experiment/'report.json').read_text(encoding='utf-8'))
    assessment=assess_scale_candidate(report)
    if not assessment['geometry_preview_accepted']:raise ValueError('Geometry candidate did not pass the screening gates.')
    if not meta.get('review_asset') or meta.get('geometry_reused_from')!=report['source']:
        raise ValueError('A matching isolated review is required.')
    for role,digest in report['source_reference_sha256'].items():
        if hashlib.sha256((folder/'references'/f'{role}.png').read_bytes()).hexdigest()!=digest:
            raise ValueError('Review references do not match the experiment.')
    hashes={lod['file']:hashlib.sha256((folder/lod['file']).read_bytes()).hexdigest() for lod in meta['lods']}
    diagnostic=folder/'diagnostics/shape-scale';diagnostic.mkdir(parents=True,exist_ok=False)
    for name in ('original.glb','shared.glb','comparison.jpg','report.json'):
        shutil.copyfile(experiment/name,diagnostic/name)
    meta['shape_scale_review']=dict(**assessment,control='diagnostics/shape-scale/original.glb',
        preview='diagnostics/shape-scale/shared.glb',report='diagnostics/shape-scale/report.json',
        comparison='diagnostics/shape-scale/comparison.jpg')
    quality=json.loads((folder/'quality-report.json').read_text(encoding='utf-8'))
    quality['shape_scale_review']=report
    process=json.loads((folder/'process.json').read_text(encoding='utf-8'))
    process['artifacts'].append(dict(file='diagnostics/shape-scale/comparison.jpg',stage='parts',kind='image',
        label='Proporções · referência, controle e escala comum',
        description='Geometria cinza em câmeras fixas. Ganho parcial na cabeça; pintura não avaliada.'))
    process['events'].append(dict(stage='parts',origin='posthoc',message='Ensaio separado de escala: candidato cinza disponível no comparador; modelo principal preservado.'))
    atomic_job_json(folder/'quality-report.json',quality);atomic_job_json(folder/'metadata.json',meta)
    atomic_job_json(folder/'process.json',process)
    job=json.loads((folder/'job.json').read_text(encoding='utf-8'));job.update(metadata=meta,process=process)
    atomic_job_json(folder/'job.json',job)
    if not all(hashlib.sha256((folder/name).read_bytes()).hexdigest()==digest for name,digest in hashes.items()):
        raise RuntimeError('Final GLBs changed unexpectedly.')
    print('Gray geometry pair attached; final GLBs unchanged.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('job',type=Path);parser.add_argument('--experiment',type=Path,required=True)
    args=parser.parse_args();attach(args.job,args.experiment)
