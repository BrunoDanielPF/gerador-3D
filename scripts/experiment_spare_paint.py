"""Controlled spare paint experiment on the existing, unapproved v4 geometry."""
import gc,json,sys
from pathlib import Path
import numpy as np,trimesh
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
from app.region_masks import MASK_MODEL,MASK_REVISION,accept_region_mask
from app.spare_geometry import select_spare
from app.reference_views import ReferenceSetSampler
from app.wheel_paint import WheelPaintSampler
from app.texturing import TextureBaker,SurfaceRenderer,pose_matrix
from app.generation_lock import run_exclusive


def main():
 import torch
 from transformers import SamModel,SamProcessor
 out=ROOT/'data/experiments/spare-paint-v1';out.mkdir(parents=True,exist_ok=True)
 folder=ROOT/'data/models/58586698-fe2e-4c0a-8507-299597fc7e84';meta=json.loads((folder/'metadata.json').read_text(encoding='utf-8'));parts=json.loads((folder/'parts.json').read_text(encoding='utf-8'))
 scene=trimesh.load(ROOT/'data/experiments/spare-depth-v4/spare-volume.glb',force='scene');print('PARTS',list(scene.geometry),flush=True)
 meshes=[]
 for name,mesh in scene.geometry.items():
  mesh=mesh.copy();part=9 if 'tire' in name else 10 if 'hub' in name else 0
  mesh.vertex_attributes['_PART_ID']=np.full((len(mesh.vertices),1),part,dtype='float32');meshes.append(mesh)
 mesh=trimesh.util.concatenate(meshes)
 mesh.vertex_attributes['_PART_ID']=np.concatenate([m.vertex_attributes['_PART_ID'] for m in meshes])
 views={role:(Image.open(folder/f'reference-{role}.png').convert('RGBA'),cam,pose_matrix(cam['position'],cam['target'],(0,1,0),cam['fov'])) for role,cam in meta['reference_cameras'].items()}
 image=views['back'][0];box=np.asarray(select_spare(parts['detections']['back'])['box']);center=(box[:2]+box[2:])/2
 rgb=Image.new('RGB',image.size,'white');rgb.paste(image,mask=image.getchannel('A'))
 processor=SamProcessor.from_pretrained(MASK_MODEL,revision=MASK_REVISION);model=SamModel.from_pretrained(MASK_MODEL,revision=MASK_REVISION,use_safetensors=True).eval().to('cuda')
 inputs=processor(images=rgb,input_boxes=[[box.tolist()]],return_tensors='pt').to('cuda')
 with torch.inference_mode():prediction=model(**inputs,multimask_output=True)
 masks=processor.image_processor.post_process_masks(prediction.pred_masks.cpu(),inputs['original_sizes'].cpu(),inputs['reshaped_input_sizes'].cpu())[0][0].numpy();scores=prediction.iou_scores[0,0].cpu().numpy();usable=[]
 for mask,score in zip(masks,scores):
  mask,report=accept_region_mask(mask,np.asarray(image)[:,:,3],box,score,[center.tolist()])
  if mask is not None:usable.append((mask,report))
 if not usable:raise ValueError('Spare mask failed; no paint applied.')
 mask,mask_report=max(usable,key=lambda item:item[1]['score']);Image.fromarray(np.uint8(mask)*255).save(out/'spare-mask.png')
 del model,inputs,prediction;gc.collect();torch.cuda.empty_cache()
 yy,xx=np.indices(mask.shape);r=np.sqrt(((xx-center[0])/((box[2]-box[0])/2))**2+((yy-center[1])/((box[3]-box[1])/2))**2);values=np.asarray(rgb)/255
 priors={9:np.median(values[mask&(r>.78)],axis=0),10:np.median(values[mask&(r<.5)],axis=0)}
 camera,matrix=views['front'][1:];report={'source_geometry':'spare-depth-v4','geometry_promoted':False,'mask':mask_report,'priors':{str(k):v.tolist() for k,v in priors.items()},'paint_reports':{}}
 for mode in ('baseline','by-part'):
  base=ReferenceSetSampler(mesh,views);sampler=base if mode=='baseline' else WheelPaintSampler(base,{4:('back',mask)},priors,scope='prototype spare only; body unchanged')
  baker=TextureBaker(mesh,views['front'][0],sampler,2048,0,calibration=(camera,matrix));result=baker(mesh,'model.glb',out)
  result.export(out/f'{mode}.glb');report['paint_reports'][mode]=sampler.last_report
  print('BAKED',mode,flush=True)
 font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',23);small=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',19)
 canvas=Image.new('RGB',(1080,1520),'#151923');d=ImageDraw.Draw(canvas)
 d.text((20,15),'Estepe — mesma geometria, duas formas de pintar',font=font,fill='white');d.text((20,52),'Esquerda: projeção livre | Direita: fonte limitada ao estepe',font=small,fill='white')
 cameras={}
 for i,role in enumerate(('back','back_left')):
  if role=='back':cam=views['back'][1]
  else:
   target=mesh.bounds.mean(axis=0);direction=np.array([1,.38,-1]);cam={'position':(target+direction/np.linalg.norm(direction)*4.6).tolist(),'target':target.tolist(),'fov':40}
  cameras[role]=cam;matrix=pose_matrix(cam['position'],cam['target'],(0,1,0),cam['fov']);rendered=[]
  for j,mode in enumerate(('baseline','by-part')):
   m=trimesh.load(out/f'{mode}.glb',force='mesh');renderer=SurfaceRenderer(m)
   try:rgba=Image.fromarray(np.uint8(np.clip(renderer.render(matrix,768),0,1)*255),'RGBA')
   finally:renderer.close()
   rgba.save(out/f'{role}-{mode}.png');rendered.append(rgba)
   tile=Image.new('RGB',(512,512),'#eee9df');scaled=rgba.resize((512,512));tile.paste(scaled,mask=scaled.getchannel('A'));canvas.paste(tile,(20+j*528,120+i*540))
  if role=='back_left':
   # Project the known spare center to create the same close-up in both renders.
   params=json.loads((ROOT/'data/experiments/spare-depth-v4/result.json').read_text(encoding='utf-8'))['fit']['parameters'];point=np.r_[params[:3],1];clip=matrix@point;xy=(clip[:2]/clip[3]*np.array([.5,-.5])+.5)*768
   box=(round(xy[0]-115),round(xy[1]-130),round(xy[0]+115),round(xy[1]+130))
   for j,rgba in enumerate(rendered):
    crop=rgba.crop(box).resize((230,260));tile=Image.new('RGB',crop.size,'#eee9df');tile.paste(crop,mask=crop.getchannel('A'));canvas.paste(tile,(160+j*528,1200))
 d.text((20,85),'Protótipo v4; não substitui o modelo principal.',font=small,fill='white');d.text((20,1480),'A pata deve permanecer; laterais sem referência recebem cor estimada.',font=small,fill='white');canvas.save(out/'comparison-mobile.jpg',quality=94)
 report['cameras']=cameras;report['visual_acceptance']=False;(out/'result.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')
 print('DONE',flush=True)


if __name__=='__main__':run_exclusive(main)
