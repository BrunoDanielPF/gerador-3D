"""Preserve the reported rear-wheel paint spill as an inspection baseline."""
import argparse,json,sys,itertools
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np
import trimesh
from PIL import Image,ImageDraw,ImageFont
from app.texturing import pose_matrix,SurfaceRenderer,camera_matrices
from app.head_projection import project_pixels

p=argparse.ArgumentParser();p.add_argument('job');p.add_argument('--output',type=Path,required=True);args=p.parse_args()
folder=ROOT/'data/models'/args.job;meta=json.loads((folder/'metadata.json').read_text(encoding='utf-8'));parts=json.loads((folder/'parts.json').read_text())
camera=meta['reference_cameras']['back'];matrix=pose_matrix(camera['position'],camera['target'],(0,1,0),camera['fov'])
mesh=trimesh.load(folder/'model.glb',force='mesh');reference=Image.open(folder/'reference-back.png').convert('RGBA');images=[reference]
for clay in (False,True):
 renderer=SurfaceRenderer(mesh,clay=clay)
 try:images.append(Image.fromarray(np.uint8(np.clip(renderer.render(matrix,512),0,1)*255)))
 finally:renderer.close()
wheel=max((x for x in parts['detections']['back'] if 'wheel' in x['label']),key=lambda x:x['score'])
box=np.array(wheel['box']);center=(box[:2]+box[2:])/2;edge=max(box[2:]-box[:2])*1.5;crop=tuple(np.rint(np.r_[center-edge/2,center+edge/2]).astype(int))
canvas=Image.new('RGB',(1536,560),'#151923');draw=ImageDraw.Draw(canvas);font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',20)
for i,(label,image) in enumerate(zip(('Referência traseira','Modelo: pintura','Modelo: forma'),images)):
 image=image.crop(crop).resize((512,512),Image.Resampling.LANCZOS);canvas.paste(image,(i*512,34),image);draw.text((i*512+10,8),label,fill='white',font=font)
args.output.mkdir(parents=True,exist_ok=True);canvas.save(args.output/'rear-wheel-paint-baseline.png')
record=dict(job=args.job,reported_issue='Bodywork colors/graphics spill onto rear wheel or spare wheel.',region='rear spare wheel shown; rear road wheels must also be reviewed',
 source_detection=wheel,crop=[int(v) for v in crop],camera=camera,geometry_changed=False,paint_changed=False,
 future_acceptance=['A tire/rim/spare surface may sample only compatible source regions','Do not remove the intended paw graphic while removing bodywork spill','Preserve wheel/body region identities across all LODs'],
 interpretation='Inspection baseline for a user-reported defect, not an automated semantic defect count.')
renderer=SurfaceRenderer(mesh)
try:positions=renderer.render(matrix,512,positions=True)
finally:renderer.close()
pixel=np.rint(center).astype(int);point=positions[pixel[1],pixel[0],:3]
if positions[pixel[1],pixel[0],3]>.5:
 radius=np.linalg.norm(np.array(camera['position'])-point)*np.tan(np.radians(camera['fov']/2))*(box[2]-box[0])/512
 corners=np.array([point+np.array([x*radius*1.35,y*radius*1.35,z*radius*.5]) for x,y,z in itertools.product((-1,1),repeat=3)])
 rotation=trimesh.transformations.rotation_matrix(np.pi/2,[1,0,0]);world=mesh.copy();world.apply_transform(rotation)
 corners=trimesh.transform_points(corners,rotation)
 records=json.loads((ROOT/'data/experiments/turnaround-pose-revised/comparison.json').read_text())['views']
 sheet=Image.new('RGB',(1536,560*3),'#151923');sheet.paste(canvas,(0,0));record['oblique_views']=[]
 for row,role in enumerate(('back_left','back_right'),1):
  fitted=next(v['current']['camera'] for v in records if v['role']==role);projection,_,_=camera_matrices(fitted['parameters'],fitted['center'])
  projected=project_pixels(corners,projection);lo=projected.min(axis=0);hi=projected.max(axis=0);middle=(lo+hi)/2;edge=max(hi-lo)*1.24
  roi=tuple(np.rint(np.r_[middle-edge/2,middle+edge/2]).astype(int));tiles=[Image.open(folder/'references'/f'{role}.png').convert('RGBA')]
  for clay in (False,True):
   renderer=SurfaceRenderer(world,clay=clay)
   try:tiles.append(Image.fromarray(np.uint8(np.clip(renderer.render(projection,512),0,1)*255)))
   finally:renderer.close()
  draw=ImageDraw.Draw(sheet)
  for col,(label,image) in enumerate(zip(('Referência','Pintura','Forma'),tiles)):
   image=image.crop(roi).resize((512,512),Image.Resampling.LANCZOS);sheet.paste(image,(col*512,row*560+34),image);draw.text((col*512+10,row*560+8),label+' · '+role,fill='white',font=font)
  record['oblique_views'].append(dict(role=role,crop=[int(v) for v in roi],camera=fitted,
      method='ROI projected from approximate spare-wheel location; comparison camera fitted previously, not true camera ground truth'))
 sheet.save(args.output/'rear-wheel-three-angles.png')
(args.output/'regression.json').write_text(json.dumps(record,indent=2),encoding='utf-8');print('Saved',args.output,flush=True)
