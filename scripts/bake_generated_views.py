"""Bake an experimental paint run into cached GLBs with original visible detail."""
import argparse,json,shutil,sys,time,uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np
import trimesh
from PIL import Image
from scipy.spatial import cKDTree
from app.multiview import MultiviewSampler
from app.texturing import TextureBaker,pose_matrix
from app.mesh import package_asset

p=argparse.ArgumentParser();p.add_argument('job');p.add_argument('--paint',type=Path,required=True);args=p.parse_args()
parent=ROOT/'data/models'/str(uuid.UUID(args.job));metadata=json.loads((parent/'metadata.json').read_text(encoding='utf-8'))
benchmark=json.loads((args.paint/'benchmark.json').read_text());assert benchmark['status']=='complete'
job_id=str(uuid.uuid4());folder=ROOT/'data/models'/job_id;folder.mkdir();start=time.perf_counter()
camera=metadata['reference_camera'];calibration=(camera,pose_matrix(camera['position'],camera['target'],(0,1,0),camera['fov']))
reference=Image.open(parent/'reference.png').convert('RGBA');lods=[]
for old in metadata['lods']:
    mesh=next(iter(trimesh.load(parent/old['file'],force='scene').geometry.values()))
    prior=np.asarray(mesh.visual.to_color().vertex_colors[:,:3],float)/255;tree=cKDTree(mesh.vertices)
    fallback=lambda points:prior[tree.query(points)[1]]
    sampler=MultiviewSampler(mesh,args.paint,fallback=fallback)
    mesh.visual=trimesh.visual.ColorVisuals(mesh=mesh,vertex_colors=np.column_stack([np.uint8(prior*255),np.full(len(prior),255)]))
    baker=TextureBaker(mesh,reference,sampler,1024,.95,calibration=calibration)
    result=baker(mesh,old['file'],folder);result.export(folder/old['file'],include_normals=True)
    lods.append(dict(file=old['file'],triangles=len(result.faces),vertices=len(result.vertices),bytes=(folder/old['file']).stat().st_size,
                     generated_view_coverage=sampler.coverage[-1],**baker.last_stats))
for name in ('source.png','reference.png','request.json','collision.glb','model-high.glb','GODOT.md'):
    if (parent/name).exists():shutil.copyfile(parent/name,folder/name)
metadata.update(lods=lods,geometry_reused_from=args.job,generation_seconds=round(time.perf_counter()-start,1),
                generator='Constrained Hunyuan body + local multiview Paint Turbo + observed reference projection',
                stage='experimental generated hidden appearance; geometry reused',
                colors='UV texture from jointly generated views, preserved visible reference, prior fallback',
                paint={'benchmark':benchmark,'folder':str(args.paint),'hidden_views_are_synthesized':True})
metadata['settings']['name']='Experimento: rodas regulares + pintura multivista'
(folder/'metadata.json').write_text(json.dumps(metadata,indent=2,ensure_ascii=False),encoding='utf-8')
with (folder/'GODOT.md').open('a',encoding='utf-8') as f:f.write('\n\nEsta versão adiciona pintura multivista gerada localmente. Partes ocultas são hipóteses visuais. Continua sem rig ou animação; detalhes e costuras exigem revisão em 360 graus.')
job={'id':job_id,'name':metadata['settings']['name'],'status':'completed','progress':100,'message':'Experimento multivista concluído.','metadata':metadata,'url':'/models/'+job_id}
(folder/'job.json').write_text(json.dumps(job,ensure_ascii=False),encoding='utf-8');package_asset(folder)
(args.paint/'result.json').write_text(json.dumps({'id':job_id,'seconds':metadata['generation_seconds']}))
print(json.dumps({'id':job_id,'seconds':metadata['generation_seconds'],'coverage':[l['generated_view_coverage'] for l in lods]},indent=2))
