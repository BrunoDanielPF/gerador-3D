"""Fixed-camera close-ups for a hat-paint experiment."""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np,trimesh
from PIL import Image,ImageDraw,ImageFont
from app.texturing import SurfaceRenderer,pose_matrix
p=argparse.ArgumentParser();p.add_argument('job');p.add_argument('--output',type=Path,required=True);args=p.parse_args();folder=ROOT/'data/models'/args.job;args.output.mkdir(parents=True,exist_ok=True)
meta=json.loads((folder/'metadata.json').read_text(encoding='utf-8'));records=json.loads((folder/'diagnostics/hat-paint/masks/regions.json').read_text(encoding='utf-8'))
models=[trimesh.load(folder/'diagnostics/hat-paint/baseline/model.glb',force='mesh'),trimesh.load(folder/'model.glb',force='mesh')]
canvas=Image.new('RGB',(1080,1820),'#151923');d=ImageDraw.Draw(canvas);font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',24);small=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',19)
d.text((20,16),'Chapéu — comparação de pintura, com a forma preservada',font=font,fill='white');d.text((20,58),'À esquerda: projeção global | À direita: fonte limitada por peça',font=small,fill='white')
for i,role in enumerate(('front','left','right')):
 cam=meta['reference_cameras'][role];matrix=pose_matrix(cam['position'],cam['target'],(0,1,0),cam['fov']);box=np.asarray(records['views'][role]['selected']['box']);cx=(box[0]+box[2])/2;cy=(box[1]+box[3])/2+20
 crop=tuple(round(n*1.5) for n in (cx-100,cy-85,cx+100,cy+115));d.text((20,110+i*550),role+' · mesma câmera e recorte',font=small,fill='white')
 for j,model in enumerate(models):
  renderer=SurfaceRenderer(model)
  try:rgba=Image.fromarray(np.uint8(np.clip(renderer.render(matrix,768),0,1)*255),'RGBA')
  finally:renderer.close()
  rgba.save(args.output/f'{role}-{j}.png');im=rgba.crop(crop).resize((490,490));tile=Image.new('RGB',im.size,'#eee9df');tile.paste(im,mask=im.getchannel('A'));canvas.paste(tile,(25+j*535,145+i*550))
report=json.loads((folder/'diagnostics/hat-paint/result.json').read_text(encoding='utf-8'))
d.text((20,1770),'Sem fonte válida: pintura anterior preservada.' if report.get('preserve_unobserved') else 'Experimento. Partes ocultas podem receber cor estimada.',font=small,fill='white');canvas.save(args.output/'comparison-mobile.jpg',quality=94)
print('SAVED',args.output/'comparison-mobile.jpg')
