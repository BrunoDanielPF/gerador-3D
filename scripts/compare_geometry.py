"""Compare engines at equal triangle budgets, without image textures."""
import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
import numpy as np
import trimesh
from PIL import Image,ImageDraw,ImageFont
from app.texturing import SurfaceRenderer,fit_reference_camera,camera_matrices

parser=argparse.ArgumentParser()
parser.add_argument('triposr',type=Path);parser.add_argument('hunyuan',type=Path);parser.add_argument('--output',type=Path,required=True)
parser.add_argument('--triangles',type=int,default=3000)
parser.add_argument('--clean',action='store_true')
args=parser.parse_args()
reference=Image.open(args.triposr/'reference.png').convert('RGBA')
panels=[];statistics=[]
for label,folder in [('TripoSR',args.triposr),('Hunyuan 2mini Turbo',args.hunyuan)]:
    data=np.load(folder/'reconstruction.npz')
    mesh=trimesh.Trimesh(data['vertices'],data['faces'],process=False)
    if label.startswith('Hunyuan'):
        # Hunyuan Y-up to common Z-up coordinates for evaluation.
        mesh.apply_transform(trimesh.transformations.rotation_matrix(np.pi/2,[1,0,0]))
    mesh.fix_normals()
    source_count=len(mesh.faces)
    removed=0
    if args.clean:
        pieces=mesh.split(only_watertight=False)
        keep=[piece for piece in pieces if len(piece.faces)>=max(40,source_count*.001)]
        if keep:
            mesh=trimesh.util.concatenate(keep)
            removed=source_count-len(mesh.faces)
    mesh=mesh.simplify_quadric_decimation(face_count=args.triangles)
    mesh.visual.vertex_colors=[180,190,205,255]
    camera,_=fit_reference_camera(mesh,reference,color_weight=0)
    renderer=SurfaceRenderer(mesh,clay=True)
    views=[]
    try:
        for rotation in (0,90,180,270):
            parameters=camera['parameters'].copy();parameters[0]=(parameters[0]+rotation)%360
            matrix,_,_=camera_matrices(parameters,camera['center'])
            views.append(renderer.render(matrix,384))
    finally:renderer.close()
    panels.append((label,views))
    statistics.append({'engine':label,'source_triangles':source_count,'compared_triangles':len(mesh.faces),
                       'removed_fragment_triangles':removed,'reference_silhouette_iou':camera['silhouette_iou'],'camera':camera})
width=384;height=384
canvas=Image.new('RGB',(width*4,940),'#151923');draw=ImageDraw.Draw(canvas)
try:font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',24);small=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',16)
except OSError:font=small=ImageFont.load_default()
for row,(label,views) in enumerate(panels):
    top=row*445
    draw.text((15,top+12),f'{label} · {args.triangles:,} triângulos · sem textura',font=font,fill='#edf0fa')
    for column,pixels in enumerate(views):
        image=Image.fromarray(np.uint8(np.clip(pixels,0,1)*255),'RGBA')
        canvas.paste(image,(column*width,top+50),image)
        draw.text((column*width+15,top+420),['Ajuste por silhueta','Órbita +90°','Órbita +180°','Órbita +270°'][column],font=small,fill='#b4bcd0')
draw.text((15,905),'Câmera ajustada por silhueta em cada motor. Sem geometria de referência para validar as partes ocultas.',font=small,fill='#b4bcd0')
args.output.parent.mkdir(parents=True,exist_ok=True);canvas.save(args.output)
report={'method':f'equal {args.triangles} triangle budgets; neutral clay; per-engine camera fitted by silhouette only','engines':statistics,
        'limitations':'Single image: silhouette score does not establish correctness of hidden geometry. Visual review required.'}
args.output.with_suffix('.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps([{k:r[k] for k in ('engine','source_triangles','compared_triangles','reference_silhouette_iou')} for r in statistics],indent=2))
