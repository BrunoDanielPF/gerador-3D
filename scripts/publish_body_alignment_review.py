"""Expose an isolated, attribute-verified paint candidate without replacing the final GLB."""
import argparse,json,sys,shutil,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np
from app.asset_attributes import load_paint_mesh
from app.body_paint import artwork_guard
from app.model_job_state import atomic_job_json
from app.mesh import package_asset

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('job',type=Path);p.add_argument('--experiment',type=Path,required=True);p.add_argument('--alignment',type=Path,required=True);args=p.parse_args()
    folder=args.job;meta=json.loads((folder/'metadata.json').read_text(encoding='utf-8'));report=json.loads((args.experiment/'report.json').read_text(encoding='utf-8'));alignment=json.loads((args.alignment/'report.json').read_text(encoding='utf-8'))
    if not meta.get('review_asset') or meta['geometry_reused_from']!=report['job'] or report['job']!=alignment['job']:raise ValueError('Matching isolated review and source geometry required.')
    if report['reference_sha256']!=alignment['reference_sha256']:raise ValueError('Reference mismatch.')
    for role,digest in report['reference_sha256'].items():
        if hashlib.sha256((folder/'references'/f'{role}.png').read_bytes()).hexdigest()!=digest:raise ValueError('Review reference mismatch.')
    hashes={lod['file']:hashlib.sha256((folder/lod['file']).read_bytes()).hexdigest() for lod in meta['lods']};validation=[]
    for level,lod in enumerate(meta['lods']):
        a=load_paint_mesh(folder/lod['file']);b=load_paint_mesh(args.experiment/f'component-{level}.glb')
        pairs=[(a.vertices,b.vertices),(a.faces,b.faces),(a.visual.uv,b.visual.uv),(a.vertex_normals,b.vertex_normals),(a.vertex_attributes['_PART_ID'],b.vertex_attributes['_PART_ID']),(a.vertex_attributes['_TANGENT'],b.vertex_attributes['_TANGENT']),(np.array(a.visual.material.normalTexture),np.array(b.visual.material.normalTexture))]
        if not all(np.array_equal(x,y) for x,y in pairs):raise ValueError('Paint candidate changed geometry or material attributes.')
        guard=artwork_guard(a.visual.material.baseColorTexture)
        if not np.array_equal(np.array(a.visual.material.baseColorTexture)[guard],np.array(b.visual.material.baseColorTexture)[guard]):raise ValueError('Protected artwork changed.')
        validation.append(dict(file=lod['file'],triangles=len(a.faces),geometry_uv_normals_parts_tangents_relieffixed=True,guarded_pixels_identical=True))
    diagnostic=folder/'diagnostics/body-alignment';diagnostic.mkdir(parents=True,exist_ok=True)
    for source,target in [(args.experiment/'component-0.glb','candidate.glb'),(args.experiment/'comparison-mobile.jpg','paint-comparison.jpg'),(args.alignment/'landmark-comparison.jpg','landmarks.jpg')]:shutil.copyfile(source,diagnostic/target)
    combined=dict(paint=report,alignment=alignment,validation=validation,visual_accepted=False,limitation='Partial sampling experiment; source geometry and final model preserved. Large paint seams remain.')
    atomic_job_json(diagnostic/'report.json',combined)
    meta['body_panel_review']=dict(experimental=True,geometry_changed=False,preview='diagnostics/body-alignment/candidate.glb',visual_accepted=False,report='diagnostics/body-alignment/report.json')
    atomic_job_json(folder/'metadata.json',meta)
    process=json.loads((folder/'process.json').read_text(encoding='utf-8'))
    for file,label,stage,kind,description in [
        ('landmarks.jpg','Janela e lanternas · validação cruzada','alignment','image','Verde: observado; rosa: anterior; azul: hipótese. Apenas a vista reservada que passou pode receber ajuste local de amostragem.'),
        ('paint-comparison.jpg','Carroceria · pintura protegida','texture','image','Referência, controle e candidato parcial. Marcas e contornos protegidos; emendas amplas permanecem.'),
        ('candidate.glb','Carroceria · candidato parcial separado','texture','model','Mesma geometria com ensaio de pintura. O modelo principal não foi substituído.')]:
        artifact=dict(file='diagnostics/body-alignment/'+file,label=label,stage=stage,kind=kind,description=description)
        process['artifacts']=[a for a in process['artifacts'] if a['file']!=artifact['file']]+[artifact]
    atomic_job_json(folder/'process.json',process)
    job=json.loads((folder/'job.json').read_text(encoding='utf-8'));job.update(metadata=meta,process=process);atomic_job_json(folder/'job.json',job);package_asset(folder)
    assert all(hashlib.sha256((folder/file).read_bytes()).hexdigest()==digest for file,digest in hashes.items())
    print(json.dumps(validation),flush=True)

if __name__=='__main__':main()
