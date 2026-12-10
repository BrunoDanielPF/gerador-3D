"""Re-run the real refinement/export pipeline using a saved neural volume."""
import argparse,json,shutil,sys,time,uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np
import trimesh
from app.turnaround import export_turnaround
from app.mesh import package_asset
from app.process_preview import ProcessJournal
from app.generation_lock import run_exclusive


def main():
    p=argparse.ArgumentParser();p.add_argument('job');p.add_argument('--output',type=Path,required=True);p.add_argument('--name',default='Capivara · calibração cruzada (volume em cache)');p.add_argument('--wheel-paint',action='store_true');p.add_argument('--normal-maps',action='store_true');p.add_argument('--preserve-thin-parts',action='store_true');p.add_argument('--precise-visibility',action='store_true');p.add_argument('--local-paint-completion',action='store_true');args=p.parse_args()
    parent=ROOT/'data/models'/str(uuid.UUID(args.job));old=json.loads((parent/'metadata.json').read_text(encoding='utf-8'))
    settings=json.loads((parent/'request.json').read_text(encoding='utf-8'));settings['name']=args.name
    if args.wheel_paint:settings['wheel_paint']=True
    if args.normal_maps:settings['normal_maps']=True
    if args.preserve_thin_parts:settings['preserve_thin_parts']=True
    if args.precise_visibility:settings['precise_visibility']=True
    if args.local_paint_completion:settings.update(local_paint_completion=True,precise_visibility=True)
    job_id=str(uuid.uuid4());folder=ROOT/'data/models'/job_id;folder.mkdir();started=time.monotonic()
    args.output.mkdir(parents=True,exist_ok=True);(args.output/'cached-submission.json').write_text(json.dumps(dict(id=job_id,geometry_reused_from=args.job)),encoding='utf-8')
    print('JOB',job_id,flush=True)
    for name in ('source.png','parts.json'):shutil.copyfile(parent/name,folder/name)
    shutil.copytree(parent/'references',folder/'references');shutil.copytree(parent/'process',folder/'process')
    (folder/'request.json').write_text(json.dumps(settings,indent=2,ensure_ascii=False),encoding='utf-8')
    journal=ProcessJournal(folder)
    journal.reuse_previews(parent)
    journal.publish(22,'Referências e volume neural reaproveitados da geração '+args.job+'.','geometry',
        dict(file='references/prepared-sheet.png',label='Referências preservadas',kind='image',description='Mesmas oito imagens da geração de controle.'),origin='reused')
    journal.publish(56,'Recalculando alinhamento e refinamento sobre o volume em cache.','alignment',
        dict(file='process/volume.glb',label='Volume preservado do controle',kind='model',description='Volume já calculado; nenhuma nova inferência neural neste teste.'))
    raw=np.load(parent/'reconstruction.npz');mesh=trimesh.Trimesh(raw['vertices'],raw['faces'],process=False)
    mesh.apply_transform(trimesh.transformations.rotation_matrix(-np.pi/2,[1,0,0]))
    try:
        metadata=export_turnaround(mesh,folder/'references',folder,settings,old.get('geometry_engine',{}),notify=journal.notify)
        metadata.update(generation_seconds=round(time.monotonic()-started,1),geometry_reused_from=args.job)
        (folder/'metadata.json').write_text(json.dumps(metadata,indent=2,ensure_ascii=False),encoding='utf-8')
        journal.publish(100,'Refinamento do volume em cache concluído.','export',dict(file='model.glb',label='Modelo final',kind='model',description='Mesmo volume neural; análise e exportação recalculadas.'))
        package_asset(folder)
        process=json.loads((folder/'process.json').read_text(encoding='utf-8'))
        job=dict(id=job_id,name=settings['name'],status='completed',progress=100,message='Refinamento em cache concluído.',metadata=metadata,process=process,url='/models/'+job_id)
        (folder/'job.json').write_text(json.dumps(job,ensure_ascii=False),encoding='utf-8')
        print('COMPLETED',job_id,flush=True)
    except Exception as error:
        (folder/'job.json').write_text(json.dumps(dict(id=job_id,name=settings['name'],status='failed',progress=journal.value,message=str(error))),encoding='utf-8')
        raise


if __name__=='__main__':run_exclusive(main)
