"""Audit exported GLBs in canonical views, not only the input-camera view."""
import argparse,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
import cv2
import numpy as np
import trimesh
from PIL import Image,ImageDraw,ImageFont
from app.texturing import SurfaceRenderer,pose_matrix

parser=argparse.ArgumentParser();parser.add_argument('job',type=Path);parser.add_argument('--output',type=Path,required=True)
args=parser.parse_args();metadata=json.loads((args.job/'metadata.json').read_text(encoding='utf-8'))
mesh=next(iter(trimesh.load(args.job/'model.glb',force='scene').geometry.values()))
target=mesh.bounds.mean(axis=0);distance=float(mesh.extents.max())*2.0
camera=metadata.get('reference_camera',{})
directions=[('Referência',np.asarray(camera.get('position',[3,2,3]))-target),('Frente',np.array([0,.35,1])),
            ('Lateral +X',np.array([1,.15,0])),('Traseira',np.array([0,.3,-1])),('Lateral -X',np.array([-1,.15,0])),('Topo',np.array([0,1,0]))]
canvas=Image.new('RGB',(384*6,850),'#151923');draw=ImageDraw.Draw(canvas)
try:font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',22)
except OSError:font=ImageFont.load_default()
report={'model':args.job.name,'method':'exported GLB, canonical views, unlit color + neutral geometry','views':[]}
for clay in (False,True):
    renderer=SurfaceRenderer(mesh,clay=clay)
    try:
        for i,(label,direction) in enumerate(directions):
            direction=direction/np.linalg.norm(direction);eye=target+direction*distance
            matrix=pose_matrix(eye,target,(0,0,-1) if label=='Topo' else (0,1,0))
            rendered=renderer.render(matrix,384)
            image=Image.fromarray(np.uint8(np.clip(rendered,0,1)*255),'RGBA')
            y=425 if clay else 0
            canvas.paste(image,(i*384,y+40),image);draw.text((i*384+12,y+8),label+(' · forma' if clay else ' · cor'),font=font,fill='#edf0fa')
            if not clay:
                gray=cv2.cvtColor(np.uint8(rendered[:,:,:3]*255),cv2.COLOR_RGB2GRAY)
                mask=rendered[:,:,3]>.5
                lap=cv2.Laplacian(gray,cv2.CV_64F)
                report['views'].append({'name':label,'foreground_pixels':int(mask.sum()),'laplacian_variance':float(lap[mask].var())})
    finally:renderer.close()
args.output.parent.mkdir(parents=True,exist_ok=True);canvas.save(args.output)
args.output.with_suffix('.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')
print('Audit saved:',args.output)
