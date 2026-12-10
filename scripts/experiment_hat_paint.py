"""Repaint exported LODs with a multi-view hat region; geometry stays fixed."""
import argparse,json,shutil,sys,time,uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np,trimesh
from PIL import Image,ImageDraw,ImageFont
from app.semantic_regions import MultiViewRegion,label_region_triangles,MaskedRegionSampler
from app.reference_views import ReferenceSetSampler
from app.texturing import TextureBaker,pose_matrix,SurfaceRenderer
from app.mesh import package_asset
from app.process_preview import ProcessJournal
from app.generation_lock import run_exclusive


def main():
 p=argparse.ArgumentParser();p.add_argument('job');p.add_argument('--masks',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--votes',type=int,default=3,choices=(2,3,4));p.add_argument('--visible-veto',action='store_true');p.add_argument('--whole-triangles',action='store_true');p.add_argument('--preserve-unobserved',action='store_true');p.add_argument('--coherent-source',action='store_true');args=p.parse_args()
 parent=ROOT/'data/models'/str(uuid.UUID(args.job));meta=json.loads((parent/'metadata.json').read_text(encoding='utf-8'));mask_report=json.loads((args.masks/'regions.json').read_text(encoding='utf-8'))
 if not mask_report['masks_ready']:raise ValueError('All four canonical hat masks must pass before painting.')
 masks={role:np.asarray(Image.open(args.masks/record['file']).convert('L'))>128 for role,record in mask_report['views'].items() if record['accepted']}
 views={role:(Image.open(parent/f'reference-{role}.png').convert('RGBA'),camera,pose_matrix(camera['position'],camera['target'],(0,1,0),camera['fov'])) for role,camera in meta['reference_cameras'].items()}
 region=MultiViewRegion(masks,views,min_votes=args.votes)
 fallback=np.median(np.concatenate([np.asarray(views[r][0],float)[masks[r],:3]/255 for r in masks]),axis=0)
 job_id=str(uuid.uuid4());folder=ROOT/'data/models'/job_id;folder.mkdir();args.output.mkdir(parents=True,exist_ok=True);(args.output/'submission.json').write_text(json.dumps(dict(id=job_id,reused_exported_lods_from=args.job,votes=args.votes)),encoding='utf-8')
 print('JOB',job_id,flush=True);started=time.monotonic()
 for file in ('source.png','request.json','model-high.glb','collision.glb','GODOT.md','reference.png','reconstruction.npz'):
  if (parent/file).exists():shutil.copyfile(parent/file,folder/file)
 for file in parent.glob('reference-*.png'):shutil.copyfile(file,folder/file.name)
 shutil.copytree(parent/'references',folder/'references');shutil.copytree(parent/'process',folder/'process')
 diagnostics=folder/'diagnostics/hat-paint';shutil.copytree(args.masks,diagnostics/'masks');baseline=diagnostics/'baseline';baseline.mkdir()
 journal=ProcessJournal(folder);journal.publish(56,'Malhas e câmeras preservadas; nenhuma nova reconstrução neural.','geometry',dict(file='process/volume.glb',label='Volume preservado do controle',kind='model',description='A forma e a escala são as mesmas do controle.'))
 journal.publish(79,'Quatro máscaras do chapéu disponíveis; identidade 3D por votação entre vistas.','parts',dict(file='diagnostics/hat-paint/masks/hat-masks.png',label='Chapéu separado do rosto',kind='image',description='Hipóteses de máscara; verde marca o chapéu. Não é prova automática de identidade.'))
 report=dict(coherent_source=args.coherent_source,parent=args.job,job=job_id,min_votes=args.votes,visible_veto=args.visible_veto,whole_triangles=args.whole_triangles,preserve_unobserved=args.preserve_unobserved,source_masks=mask_report,fallback_color=fallback.tolist(),levels=[],overall_visual_acceptance=False,scope='hat surface only; no geometry refinement, rig or animation')
 cam,matrix=views['front'][1:];lods=[]
 for level,old_lod in enumerate(meta['lods']):
  name=old_lod['file'];mesh=trimesh.load(parent/name,force='mesh')
  if args.visible_veto:
   renderer=SurfaceRenderer(mesh)
   try:depths={r:renderer.render(v[2],512,positions=True) for r,v in views.items()}
   finally:renderer.close()
   region=MultiViewRegion(masks,views,min_votes=args.votes,visible_surfaces=depths,extent=float(mesh.extents.max()))
  mesh,identity=label_region_triangles(mesh,region,whole_triangles=args.whole_triangles)
  row=dict(file=name,identity=identity)
  for mode,target in (('baseline',baseline),('candidate',folder)):
   base=ReferenceSetSampler(mesh,views);sampler=base if mode=='baseline' else MaskedRegionSampler(base,masks,fallback,preserve_unobserved=args.preserve_unobserved)
   if mode=='candidate' and args.coherent_source:
    from app.hat_band import CoherentHatSampler
    hat_points=mesh.vertices[np.asarray(mesh.vertex_attributes['_PART_ID']).reshape(-1)==20]
    sampler=CoherentHatSampler(base,masks,np.median(hat_points,axis=0))
   baker=TextureBaker(mesh,views['front'][0],sampler,meta['settings'].get('texture_resolution',2048),0,calibration=(cam,matrix))
   result=baker(mesh,name,target)
   if not np.array_equal(np.unique(result.vertices,axis=0),np.unique(mesh.vertices,axis=0)):raise ValueError('Paint test changed vertex positions.')
   result.export(target/name,include_normals=True);row[mode]=sampler.last_report
   if mode=='candidate':
    record=dict(old_lod,bytes=(folder/name).stat().st_size,vertices=len(result.vertices),**baker.last_stats)
    record['projection_quality']=sampler.last_report;record['appearance_revision']='experimental-multiview-hat-v1';lods.append(record)
  report['levels'].append(row);journal.publish(84+level*4,'Pintura do chapéu exportada no nível '+str(level)+'.','texture')
 report['seconds']=round(time.monotonic()-started,1);(diagnostics/'result.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')
 metadata=dict(meta);metadata.update(lods=lods,generation_seconds=report['seconds'],geometry_reused_from=args.job,reuses_exported_lods=True,hat_paint=dict(applied=True,experimental=True,report='diagnostics/hat-paint/result.json',mask='diagnostics/hat-paint/masks/hat-masks.png'),head_alignment=meta['head_alignment'])
 metadata['generator']='Experimental hat paint refinement; exported geometry reused';metadata['structural_experiments']={'hat_paint':{'applied_to_final_model':False,'baseline':'diagnostics/hat-paint/baseline/model.glb','preview':'model.glb'}}
 (folder/'metadata.json').write_text(json.dumps(metadata,indent=2,ensure_ascii=False),encoding='utf-8')
 (folder/'quality-report.json').write_text(json.dumps(dict(hat_paint=report,diagnostic_models=lods[0].get('diagnostic_models',{})),indent=2,ensure_ascii=False),encoding='utf-8')
 journal.publish(100,'Experimento de pintura concluído; forma do controle preservada.','export',dict(file='model.glb',label='Chapéu: pintura experimental',kind='model',description='Mesmo modelo, com a origem da pintura limitada por máscaras na região estimada do chapéu.'))
 job=dict(id=job_id,name='Pescador · chapéu separado na pintura (experimental)',status='completed',progress=100,message='Experimento pronto para comparação.',metadata=metadata,process=json.loads((folder/'process.json').read_text(encoding='utf-8')),url='/models/'+job_id)
 (folder/'job.json').write_text(json.dumps(job,ensure_ascii=False),encoding='utf-8');package_asset(folder)
 args.output.joinpath('result.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')
 print('COMPLETED',job_id,flush=True)


if __name__=='__main__':run_exclusive(main)
