"""Render controlled before/after road-wheel painting comparisons."""
import argparse,json,sys
from pathlib import Path
import numpy as np,trimesh
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
from app.texturing import SurfaceRenderer,pose_matrix
p=argparse.ArgumentParser();p.add_argument('before');p.add_argument('after');p.add_argument('--name',required=True);p.add_argument('--output',type=Path,required=True);args=p.parse_args();args.output.mkdir(parents=True,exist_ok=True)
font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',24);small=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',19)
folders=[ROOT/'data/models'/j for j in (args.before,args.after)];meta=json.loads((folders[1]/'metadata.json').read_text(encoding='utf-8'))
meshes=[trimesh.load(f/'model.glb',force='mesh') for f in folders];report={'before':args.before,'after':args.after,'cameras':{},'lods':meta['lods']}
canvas=Image.new('RGB',(1080,1810),'#151923');d=ImageDraw.Draw(canvas)
d.text((20,16),args.name+' — pintura por roda (experimento)',font=font,fill='white')
d.text((20,58),'À esquerda: anterior | À direita: candidato',font=small,fill='white')
for i,role in enumerate(('left','back_left','front_right')):
 if role in meta['reference_cameras']:cam=meta['reference_cameras'][role]
 else:
  direction=np.array([1,.38,-1] if role=='back_left' else [-1,.38,1]);target=meshes[0].bounds.mean(axis=0);cam={'position':(target+direction/np.linalg.norm(direction)*4.7).tolist(),'target':target.tolist(),'fov':40}
 report['cameras'][role]=cam;matrix=pose_matrix(cam['position'],cam['target'],(0,1,0),cam['fov']);y=125+i*545
 d.text((20,y-30),role+' · mesma câmera para os dois modelos',font=small,fill='white')
 for j,mesh in enumerate(meshes):
  renderer=SurfaceRenderer(mesh)
  try:rgba=Image.fromarray(np.uint8(np.clip(renderer.render(matrix,512),0,1)*255),'RGBA')
  finally:renderer.close()
  rgba.save(args.output/f'{role}-{j}.png');tile=Image.new('RGB',(512,512),'#eee9df');tile.paste(rgba,mask=rgba.getchannel('A'));canvas.paste(tile,(20+j*528,y))
d.text((20,1760),'Somente rodas de rodagem. Estepe e cauda ainda sem correção.',font=small,fill='white');canvas.save(args.output/'comparison-mobile.jpg',quality=94)
(args.output/'comparison.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')
print('SAVED',args.output/'comparison-mobile.jpg')
