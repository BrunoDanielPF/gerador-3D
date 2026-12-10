"""Render actual exported GLBs with identical cameras and unlit base colors."""
import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
import numpy as np
import trimesh
from PIL import Image,ImageDraw,ImageFont
from app.texturing import SurfaceRenderer,pose_matrix

parser=argparse.ArgumentParser()
parser.add_argument('before',type=Path);parser.add_argument('after',type=Path);parser.add_argument('--output',type=Path,required=True)
parser.add_argument('--independent-cameras',action='store_true')
parser.add_argument('--before-label',default='Antes · cores nos vértices')
parser.add_argument('--after-label',default='Depois · textura UV + projeção')
args=parser.parse_args()
metadata=json.loads((args.after/'metadata.json').read_text(encoding='utf-8'))
camera=metadata['reference_camera']
matrix=pose_matrix(camera['position'],camera['target'],(0,1,0),camera['fov'])
renders=[]
for folder in (args.before,args.after):
    if args.independent_cameras:
        own=json.loads((folder/'metadata.json').read_text(encoding='utf-8'))['reference_camera']
        matrix=pose_matrix(own['position'],own['target'],(0,1,0),own['fov'])
    mesh=next(iter(trimesh.load(folder/'model.glb',force='scene').geometry.values()))
    renderer=SurfaceRenderer(mesh)
    try:renders.append(renderer.render(matrix,512))
    finally:renderer.close()
reference=np.asarray(Image.open(args.after/'reference.png').resize((512,512),Image.Resampling.LANCZOS),dtype=float)/255
common=(reference[:,:,3]>.9)&(renders[0][:,:,3]>.5)&(renders[1][:,:,3]>.5)
errors=[float(np.abs(render[:,:,:3][common]-reference[:,:,:3][common]).mean()) for render in renders]
ious=[]
for render in renders:
    refmask=reference[:,:,3]>.5;mask=render[:,:,3]>.5
    ious.append(float((refmask&mask).sum()/max(1,(refmask|mask).sum())))
report={'comparison':('each model aligned to reference' if args.independent_cameras else 'same camera')+', unlit base colors; common foreground pixels only','color_mae_before':errors[0],'color_mae_after':errors[1],
        'color_error_reduction_percent':round((1-errors[1]/errors[0])*100,1),'silhouette_iou_before':ious[0],'silhouette_iou_after':ious[1],
        'warning':'Camera fitted and texture projected from this image. This evaluates this reference view only, not unseen geometry or novel views.'}
width=512;canvas=Image.new('RGB',(width*3,610),'#151923');draw=ImageDraw.Draw(canvas)
try:font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',23);small=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',15)
except OSError:font=small=ImageFont.load_default()
for i,(title,pixels) in enumerate(zip(('Imagem de referência',args.before_label,args.after_label),[reference,*renders])):
    draw.text((i*width+15,14),title,font=font,fill='#edf0fa')
    image=Image.fromarray(np.uint8(np.clip(pixels,0,1)*255),'RGBA')
    canvas.paste(image,(i*width,55),image)
caption='cada motor alinhado à referência' if args.independent_cameras else 'mesma câmera'
draw.text((15,578),f'GLBs reais • {caption} • cores sem iluminação • avaliação apenas da vista da referência',font=small,fill='#b4bcd0')
args.output.parent.mkdir(parents=True,exist_ok=True);canvas.save(args.output)
args.output.with_suffix('.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')
print(json.dumps(report,indent=2,ensure_ascii=True))
