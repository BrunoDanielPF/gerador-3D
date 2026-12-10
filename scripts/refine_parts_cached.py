"""Refine named-reference appearance with unchanged LOD geometry and camera fits."""
import argparse,json,shutil,sys,time,uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np
import trimesh
from PIL import Image
from app.mesh import godot_transform,package_asset
from app.texturing import pose_matrix
from app.head_projection import build_head_alignment
from app.reference_views import ReferenceSetBaker,ReferenceSetSampler,CoherentHeadSampler

p=argparse.ArgumentParser();p.add_argument('job');p.add_argument('--parts',type=Path,required=True);p.add_argument('--wheels',action='store_true');p.add_argument('--blend-compatible',action='store_true');p.add_argument('--fixed-head-calibration',action='store_true');args=p.parse_args()
parent=ROOT/'data/models'/str(uuid.UUID(args.job));old=json.loads((parent/'metadata.json').read_text(encoding='utf-8'))
job_id=str(uuid.uuid4());folder=ROOT/'data/models'/job_id;folder.mkdir();started=time.perf_counter()
data=np.load(parent/'reconstruction.npz');raw=trimesh.Trimesh(data['vertices'],data['faces'],process=False)
transform=godot_transform(raw,old['size_m']);inverse=np.linalg.inv(transform)
views={}
for role,camera in old['reference_cameras'].items():
    camera=camera.copy()
    for key in ('position','target'):camera[key]=trimesh.transform_points([camera[key]],inverse)[0].tolist()
    image=Image.open(parent/old['reference_images'][role]).convert('RGBA')
    views[role]=(image,camera,pose_matrix(camera['position'],camera['target'],fov=camera['fov']))
base=next(iter(trimesh.load(parent/'model.glb',force='scene').geometry.values()));base.apply_transform(inverse)
base.visual=trimesh.visual.ColorVisuals(mesh=base,vertex_colors=[183,123,62,255])
parts=json.loads(args.parts.read_text());region,patches,head_report=build_head_alignment(base,views,parts,parent/'references',notify=lambda s:print(s,flush=True))
if (args.blend_compatible or args.fixed_head_calibration) and old.get('head_alignment',{}).get('applied'):
    # Keep local head calibration fixed as well as global cameras/LOD geometry.
    for role,(image,_,_) in list(patches.items()):
        camera=old['head_alignment']['patches'][role]['camera']
        patches[role]=(image,camera,pose_matrix(camera['position'],camera['target'],fov=camera['fov']))
    head_report=old['head_alignment'].copy()
(folder/'head-alignment.json').write_text(json.dumps(head_report,indent=2),encoding='utf-8')
if not head_report['applied']:raise RuntimeError(head_report['reason'])
diagnostic_dir=folder/'diagnostics';diagnostic_dir.mkdir(exist_ok=True)
for role,(image,_,_) in patches.items():image.save(diagnostic_dir/f'head-reference-{role}.png')
# Measure source-label transitions on the same face adjacency, not an image-specific pixel score.
metrics={};mask=region.mask(base.triangles_center);adj=base.face_adjacency
edges=adj[mask[adj].all(axis=1)]
for label,sampler in [('before',ReferenceSetSampler(base,views)),('after',CoherentHeadSampler(base,views,region,patches))]:
    sampler.sample_surface(base.triangles_center,base.face_normals);labels=sampler.last_labels
    valid=edges[(labels[edges]>=0).all(axis=1)]
    metrics[label]={'head_shared_edges':len(valid),'source_switch_fraction':float((labels[valid[:,0]]!=labels[valid[:,1]]).mean()) if len(valid) else 0,
                    'projection_quality':sampler.last_report}
head_report['source_coherence']=metrics
wheel_report=None;wheel_body=None;new_hull=None
if args.wheels:
    from app.vehicle_structure import fit_vehicle_wheels,remove_wheel_volumes,constrained_vehicle_lod
    from app.mesh import collision_hull
    world=raw.copy();world.apply_transform(transform);world.fix_normals()
    cameras={r:pose_matrix(c['position'],c['target'],(0,1,0),c['fov']) for r,c in old['reference_cameras'].items()}
    parameters,wheel_report=fit_vehicle_wheels(cameras,parts['detections'],world.extents[0],old['size_m'])
    if parameters is None:raise RuntimeError(wheel_report['reason'])
    print('Regularizing wheels:',wheel_report['rms_pixels'],flush=True)
    wheel_body=remove_wheel_volumes(world,parameters)
lods=[]
for level,previous in enumerate(old['lods']):
    if wheel_body is not None:
        mesh,wheel_lod=constrained_vehicle_lod(wheel_body,parameters,previous['triangles'],(32,20,12)[level])
        if level==0:new_hull=collision_hull(mesh)
    else:
        mesh=next(iter(trimesh.load(parent/previous['file'],force='scene').geometry.values()));wheel_lod=None
    mesh.apply_transform(inverse);mesh.visual=trimesh.visual.ColorVisuals(mesh=mesh,vertex_colors=[183,123,62,255])
    baker=ReferenceSetBaker(mesh,views,old['settings'].get('texture_resolution',1024),head_alignment=(region,patches),blend_compatible=args.blend_compatible)
    refined=baker(mesh,previous['file'],folder);refined.apply_transform(transform);refined.export(folder/previous['file'],include_normals=True)
    # Diagnostic models are created before normalization; use the identical world transform.
    for relative in baker.last_stats.get('diagnostic_models',{}).values():
        diagnostic=next(iter(trimesh.load(folder/relative,force='scene').geometry.values()));diagnostic.apply_transform(transform);diagnostic.export(folder/relative)
    lods.append(dict(file=previous['file'],triangles=len(refined.faces),vertices=len(refined.vertices),bytes=(folder/previous['file']).stat().st_size,**baker.last_stats))
    if wheel_lod:lods[-1]['structure']=wheel_lod
for file in ('source.png','reference.png','reconstruction.npz','collision.glb','model-high.glb','GODOT.md','request.json'):
    if (parent/file).exists():shutil.copyfile(parent/file,folder/file)
for role,file in old['reference_images'].items():shutil.copyfile(parent/file,folder/file)
shutil.copytree(parent/'references',folder/'references');shutil.copyfile(args.parts,folder/'parts.json')
settings=old['settings'].copy();settings.update(name='Capivara — projeção coerente da cabeça',coherent_parts=True,regular_wheels=args.wheels or old['settings'].get('regular_wheels',False),blend_compatible=args.blend_compatible)
metadata=dict(old,lods=lods,settings=settings,geometry_reused_from=args.job,generation_seconds=round(time.perf_counter()-started,1),
              generator='Cached Hunyuan shape + detected head region + coherent local head projection',
              head_alignment=head_report,stage='appearance only; identical LOD geometry; experimental part alignment')
if wheel_report:
    metadata.update(wheel_structure=wheel_report,stage='cached source; constrained wheels and locally corrected head texture')
    new_hull.export(folder/'collision.glb');metadata['collision']={'file':'collision.glb','type':'convex approximation','triangles':len(new_hull.faces)}
    metadata['settings']['name']='Capivara — cabeça refinada e rodas regulares'
(folder/'metadata.json').write_text(json.dumps(metadata,indent=2,ensure_ascii=False),encoding='utf-8')
(folder/'head-alignment.json').write_text(json.dumps(head_report,indent=2),encoding='utf-8')
(folder/'request.json').write_text(json.dumps(settings,indent=2,ensure_ascii=False),encoding='utf-8')
job=dict(id=job_id,name=settings['name'],status='completed',progress=100,message='Refinamento de partes pronto para comparação.',metadata=metadata,url='/models/'+job_id)
(folder/'job.json').write_text(json.dumps(job,ensure_ascii=False),encoding='utf-8');package_asset(folder)
(args.parts.parent/'result.json').write_text(json.dumps({'id':job_id,'head_alignment':head_report,'seconds':metadata['generation_seconds']},indent=2))
print(json.dumps({'id':job_id,'seconds':metadata['generation_seconds'],'coherence':metrics},indent=2),flush=True)
