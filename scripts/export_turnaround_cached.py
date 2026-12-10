"""Make a reviewable Godot package from a completed multiview benchmark."""
import argparse,json,shutil,sys,time,uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np
import trimesh
from app.turnaround import export_turnaround
from app.mesh import package_asset
p=argparse.ArgumentParser();p.add_argument('benchmark',type=Path);p.add_argument('--references',type=Path,required=True);p.add_argument('--sheet',type=Path,required=True);p.add_argument('--texture-views',type=int,choices=(4,8),default=4);args=p.parse_args()
job_id=str(uuid.uuid4());asset_id=str(uuid.uuid4());folder=ROOT/'data/models'/job_id;folder.mkdir();started=time.perf_counter()
shutil.copyfile(args.sheet,folder/'source.png');shutil.copyfile(args.sheet,ROOT/'data/assets'/f'{asset_id}.png')
data=np.load(args.benchmark/'reconstruction.npz');mesh=trimesh.Trimesh(data['vertices'],data['faces'],process=False)
stats=json.loads((args.benchmark/'benchmark.json').read_text())
settings=dict(engine='hunyuan-mv',asset_id=asset_id,name='Capivara multivista — quatro referências',triangles=8000,resolution=256,
              size_m=2.0,flat=False,remove_bg=True,appearance='texture',texture_resolution=1024,projection_strength=.95,texture_views=args.texture_views)
(folder/'request.json').write_text(json.dumps(settings,indent=2,ensure_ascii=False),encoding='utf-8')
metadata=export_turnaround(mesh,args.references,folder,settings,stats,notify=lambda p,s:print(p,s,flush=True))
metadata.update(generation_seconds=round(time.perf_counter()-started,1),geometry_reused_from=str(args.benchmark))
(folder/'metadata.json').write_text(json.dumps(metadata,indent=2,ensure_ascii=False),encoding='utf-8');package_asset(folder)
job=dict(id=job_id,name=settings['name'],status='completed',progress=100,message='Experimento multivista concluído.',metadata=metadata,url='/models/'+job_id)
(folder/'job.json').write_text(json.dumps(job,ensure_ascii=False),encoding='utf-8')
(args.benchmark/f'result-texture{args.texture_views}.json').write_text(json.dumps({'id':job_id,'seconds':metadata['generation_seconds']}))
print(json.dumps({'id':job_id,'seconds':metadata['generation_seconds']}),flush=True)
