"""Attach a completed head assessment to a matching isolated review job."""
import argparse,json,sys,shutil,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
from app.model_job_state import atomic_job_json
from app.mesh import package_asset

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('job',type=Path);p.add_argument('--experiment',type=Path,required=True);args=p.parse_args()
    folder=args.job;meta=json.loads((folder/'metadata.json').read_text(encoding='utf-8'));report=json.loads((args.experiment/'report.json').read_text(encoding='utf-8'))
    if not meta.get('review_asset') or meta.get('geometry_reused_from')!=report['job']:raise ValueError('A matching isolated review is required.')
    hashes={lod['file']:hashlib.sha256((folder/lod['file']).read_bytes()).hexdigest() for lod in meta['lods']}
    diagnostic=folder/'diagnostics/head-quality';diagnostic.mkdir(parents=True,exist_ok=False)
    for name in ('comparison.jpg','report.json'):shutil.copyfile(args.experiment/name,diagnostic/name)
    preview=None
    if report['automatic_paint_acceptance']:
        shutil.copyfile(args.experiment/'candidate.glb',diagnostic/'candidate.glb');preview='diagnostics/head-quality/candidate.glb'
    meta['head_quality_cycle']=dict(report='diagnostics/head-quality/report.json',comparison='diagnostics/head-quality/comparison.jpg',geometry_status=report['geometry']['status'],paint_candidate_accepted=report['automatic_paint_acceptance'],applied_to_final_model=False,full_visual_acceptance=False,preview=preview,decision=report['decision'])
    quality=json.loads((folder/'quality-report.json').read_text(encoding='utf-8'));quality['head_quality_cycle']=report;atomic_job_json(folder/'quality-report.json',quality);atomic_job_json(folder/'metadata.json',meta)
    process=json.loads((folder/'process.json').read_text(encoding='utf-8'));process['artifacts'].append(dict(file='diagnostics/head-quality/comparison.jpg',stage='parts',kind='image',label='Cabeça · avaliação de forma e pintura',description='Referência, mestre cinza, LOD cinza, pintura anterior e tentativa recusada. O controle principal foi preservado.'))
    process['events'].append(dict(stage='parts',origin='posthoc',message='Ciclo da cabeça: forma exige revisão; cinco tentativas de pintura recusadas nas verificações entre vistas.'))
    atomic_job_json(folder/'process.json',process);job=json.loads((folder/'job.json').read_text(encoding='utf-8'));job.update(metadata=meta,process=process);atomic_job_json(folder/'job.json',job);package_asset(folder)
    assert all(hashlib.sha256((folder/name).read_bytes()).hexdigest()==digest for name,digest in hashes.items())
    print('Assessment attached; final model GLBs unchanged.')

if __name__=='__main__':main()
