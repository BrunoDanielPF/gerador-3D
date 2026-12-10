"""Separate source projection errors from UV-baking artifacts using direct shading."""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import cv2,numpy as np,trimesh
from PIL import Image,ImageDraw,ImageFont
from app.texturing import SurfaceRenderer,pose_matrix
from app.reference_views import ReferenceSetSampler
folder=ROOT/'data/models/6763ba43-250c-4761-9c2d-e7c7f66817d6';baseline=ROOT/'data/models/1f38e1d9-340d-466f-a923-74be69ccff6b/diagnostics/hat-paint/baseline/model.glb';out=ROOT/'data/experiments/hat-band-uv-diagnostic';out.mkdir(parents=True,exist_ok=True)
meta=json.loads((folder/'metadata.json').read_text(encoding='utf-8'));views={r:(Image.open(folder/f'reference-{r}.png').convert('RGBA'),cam,pose_matrix(cam['position'],cam['target'],(0,1,0),cam['fov'])) for r,cam in meta['reference_cameras'].items()}
mesh=trimesh.load(folder/'model.glb',force='mesh');uv=trimesh.load(baseline,force='mesh');sampler=ReferenceSetSampler(mesh,views);normal_renderer=SurfaceRenderer(mesh,normal_pass=True);uv_renderer=SurfaceRenderer(uv)
canvas=Image.new('RGB',(1080,1810),'#151923');d=ImageDraw.Draw(canvas);font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',23);small=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',19)
d.text((20,15),'Diagnóstico: textura UV versus projeção direta',font=font,fill='white');d.text((20,55),'Esquerda: UV atual | Direita: mesmas fontes sem atlas UV',font=small,fill='white');rows=[]
try:
 for i,role in enumerate(('front','left','right')):
  image,cam,matrix=views[role];positions=normal_renderer.render(matrix,768,positions=True);normals=normal_renderer.render(matrix,768);visible=positions[:,:,3]>.5
  direct=np.zeros_like(positions);direct[visible,:3]=sampler.sample_surface(positions[visible,:3],normals[visible,:3]);direct[visible,3]=1
  baked=uv_renderer.render(matrix,768)
  for name,array in [('direct',direct),('uv',baked)]:Image.fromarray(np.uint8(np.clip(array,0,1)*255),'RGBA').save(out/f'{role}-{name}.png')
  mask=np.asarray(Image.open(ROOT/f'data/experiments/hat-paint-v2/fisher/hat-{role}.png').resize((768,768)))>128;mask&=visible
  rows.append(dict(role=role,hat_mean_color_difference=float(np.abs(direct[:,:,:3]-baked[:,:,:3])[mask].mean()),hat_large_difference_fraction=float((np.max(np.abs(direct[:,:,:3]-baked[:,:,:3]),axis=2)[mask]>.12).mean())))
  records=json.loads((ROOT/'data/experiments/hat-paint-v2/fisher/regions.json').read_text(encoding='utf-8'));box=np.asarray(records['views'][role]['selected']['box']);cx=(box[0]+box[2])/2;cy=(box[1]+box[3])/2+20;crop=tuple(round(n*1.5) for n in (cx-100,cy-85,cx+100,cy+115))
  d.text((20,110+i*550),role+' · mesma câmera',font=small,fill='white')
  for j,array in enumerate((baked,direct)):
   im=Image.fromarray(np.uint8(np.clip(array,0,1)*255),'RGBA').crop(crop).resize((490,490));tile=Image.new('RGB',im.size,'#eee9df');tile.paste(im,mask=im.getchannel('A'));canvas.paste(tile,(25+j*535,145+i*550))
finally:normal_renderer.close();uv_renderer.close()
canvas.save(out/'comparison-mobile.jpg',quality=94);(out/'result.json').write_text(json.dumps(rows,indent=2),encoding='utf-8');print(rows)
