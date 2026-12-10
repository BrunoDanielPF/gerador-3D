"""Refine a saved reconstruction without rerunning the neural shape model."""
import argparse
import json
import shutil
import sys
import time
import uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT))
import numpy as np
import trimesh
from PIL import Image
from scipy.spatial import cKDTree
from app.geometry import transfer_prior_colors
from app.mesh import export_asset,package_asset
from app.texturing import TextureBaker

parser=argparse.ArgumentParser()
parser.add_argument('job_id');parser.add_argument('--name',default='Refinamento com visibilidade por LOD')
args=parser.parse_args();parent=ROOT/'data'/'models'/str(uuid.UUID(args.job_id))
source_metadata=json.loads((parent/'metadata.json').read_text(encoding='utf-8'))
settings=json.loads((parent/'request.json').read_text(encoding='utf-8'));settings['name']=args.name
job_id=str(uuid.uuid4());folder=ROOT/'data'/'models'/job_id;folder.mkdir()
for name in ('source.png','reference.png','reconstruction.npz','color-prior.npz'):
    if (parent/name).exists():shutil.copyfile(parent/name,folder/name)
(folder/'request.json').write_text(json.dumps(settings,indent=2,ensure_ascii=False),encoding='utf-8')
start=time.monotonic();data=np.load(folder/'reconstruction.npz')
mesh=trimesh.Trimesh(data['vertices'],data['faces'],vertex_colors=data['colors'],process=False)
reference=Image.open(folder/'reference.png').convert('RGBA');calibration=None
if (folder/'color-prior.npz').exists():
    prior_data=np.load(folder/'color-prior.npz')
    prior=trimesh.Trimesh(prior_data['vertices'],prior_data['faces'],vertex_colors=prior_data['colors'],process=False)
    mesh,sampler,calibration=transfer_prior_colors(mesh,prior,reference)
else:
    tree=cKDTree(mesh.vertices);colors=np.asarray(mesh.visual.vertex_colors[:,:3],dtype=float)/255
    def sampler(points):return colors[tree.query(points)[1]]
baker=TextureBaker(mesh,reference,sampler,settings.get('texture_resolution',1024),settings.get('projection_strength',.95),calibration=calibration)
metadata=export_asset(mesh,folder,settings['triangles'],settings['size_m'],settings['flat'],settings,appearance=baker)
metadata.update(generator=source_metadata['generator'],geometry_engine=source_metadata.get('geometry_engine'),
                geometry_reused_from=args.job_id,generation_seconds=round(time.monotonic()-start,1),
                stage='cached geometry; appearance and collider refinement only')
(folder/'metadata.json').write_text(json.dumps(metadata,indent=2,ensure_ascii=False),encoding='utf-8')
package_asset(folder)
job={'id':job_id,'name':args.name,'status':'completed','progress':100,'message':'Refinamento concluído com reconstrução reutilizada.','metadata':metadata,'url':'/models/'+job_id}
(folder/'job.json').write_text(json.dumps(job,ensure_ascii=False),encoding='utf-8')
print(json.dumps({'id':job_id,'seconds':metadata['generation_seconds'],'url':job['url']},indent=2))
(ROOT/'data'/'cached-refinement-test.json').write_text(json.dumps({'id':job_id}),encoding='utf-8')
