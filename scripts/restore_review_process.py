"""Restore real copied evidence on an isolated paint-review job, with provenance."""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
from app.process_preview import ProcessJournal
from app.model_job_state import atomic_job_json
from app.mesh import package_asset

def restore(folder):
    folder=Path(folder);meta=json.loads((folder/'metadata.json').read_text(encoding='utf-8'))
    if meta.get('review_asset') is not True:raise ValueError('Only isolated review jobs may be restored.')
    source_id=meta['geometry_reused_from']
    import uuid
    source=folder.parent/str(uuid.UUID(source_id))
    journal=ProcessJournal(folder);journal.reuse_previews(source)
    journal.publish(80,'Máscaras do componente preservadas para inspeção.','parts',dict(file='diagnostics/spare-component/masks.jpg',stage='parts',kind='image',label='Fontes do estepe',description='Máscaras usadas na revisão da pintura.'))
    journal.publish(96,'Texturas candidatas disponíveis para comparar com o controle.','texture',dict(file='model.glb',kind='model',label='Candidato parcial do estepe',description='Pintura candidata sobre geometria preservada; emendas amplas permanecem.'))
    journal.publish(100,'Histórico e prévias restaurados; etapas anteriores identificadas como reutilizadas.','export')
    job=json.loads((folder/'job.json').read_text(encoding='utf-8'));job['process']=json.loads((folder/'process.json').read_text(encoding='utf-8'));job['message']='Revisão experimental; histórico preservado e emendas amplas pendentes.'
    atomic_job_json(folder/'job.json',job);package_asset(folder)
    return job

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('job',type=Path);args=p.parse_args();restore(args.job)
