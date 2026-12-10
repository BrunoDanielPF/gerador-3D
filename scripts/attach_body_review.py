"""Attach observed body diagnostics to a matching isolated review, preserving models."""
import argparse,json,shutil,sys,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
from app.model_job_state import atomic_job_json
from app.mesh import package_asset

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('job',type=Path);p.add_argument('experiment',type=Path);args=p.parse_args()
    folder=args.job;report=json.loads((args.experiment/'report.json').read_text(encoding='utf-8'));meta=json.loads((folder/'metadata.json').read_text(encoding='utf-8'))
    if not meta.get('review_asset') or meta.get('geometry_reused_from')!=report['job']:raise ValueError('A matching isolated review is required.')
    for role,expected in report['reference_sha256'].items():
        if hashlib.sha256((folder/'references'/f'{role}.png').read_bytes()).hexdigest()!=expected:raise ValueError('Reference mismatch.')
    models={lod['file']:hashlib.sha256((folder/lod['file']).read_bytes()).hexdigest() for lod in meta['lods']}
    diagnostic=folder/'diagnostics/body-panels';diagnostic.mkdir(parents=True,exist_ok=True)
    process=json.loads((folder/'process.json').read_text(encoding='utf-8'))
    for name,label,stage,description in (
        ('body-masks.jpg','Carroceria e estepe · hipóteses','parts','Verde: pixels candidatos de painéis; roxo: estepe excluído. Máscaras experimentais específicas para a paleta quente.'),
        ('comparison-mobile.jpg','Pintura da carroceria · ensaio recusado','texture','Referência, controle e candidato recusado: degradou desenhos do para-choque e manteve emendas grandes. O resultado principal foi preservado.'),
        ('geometry-diagnosis.jpg','Volume cinza e pintura · diagnóstico','geometry','Referência, volume sem pintura e controle: comparação local para distinguir forma de projeção duplicada.')):
        shutil.copyfile(args.experiment/name,diagnostic/name);artifact=dict(file='diagnostics/body-panels/'+name,kind='image',stage=stage,label=label,description=description)
        process['artifacts']=[a for a in process['artifacts'] if a['file']!=artifact['file']]+[artifact]
    shutil.copyfile(args.experiment/'report.json',diagnostic/'report.json')
    atomic_job_json(folder/'process.json',process)
    job=json.loads((folder/'job.json').read_text(encoding='utf-8'));job['process']=process;atomic_job_json(folder/'job.json',job)
    package_asset(folder)
    assert all(hashlib.sha256((folder/file).read_bytes()).hexdigest()==value for file,value in models.items())
    print('Diagnostics attached; final models unchanged.')

if __name__=='__main__':main()
