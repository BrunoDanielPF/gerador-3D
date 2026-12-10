"""Compare unchanged geometry with fixed cameras; show head detail and full views."""
import argparse,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
import numpy as np
import trimesh
from PIL import Image,ImageDraw,ImageFont
from scipy.spatial import cKDTree
from app.texturing import SurfaceRenderer,camera_matrices
from app.parts import select_head
p=argparse.ArgumentParser();p.add_argument('before',type=Path);p.add_argument('after',type=Path)
p.add_argument('--cameras',type=Path,required=True);p.add_argument('--parts',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--allow-geometry-change',action='store_true');args=p.parse_args()
records=json.loads(args.cameras.read_text())['views'];parts=json.loads(args.parts.read_text())['detections']
meshes=[next(iter(trimesh.load(folder/'model.glb',force='scene').geometry.values())) for folder in (args.before,args.after)]
deviation=float(cKDTree(meshes[0].vertices).query(meshes[1].vertices)[0].max())
if not args.allow_geometry_change:assert deviation<1e-5 and len(meshes[0].faces)==len(meshes[1].faces),'Comparison requires unchanged geometry.'
for mesh in meshes:mesh.apply_transform(trimesh.transformations.rotation_matrix(np.pi/2,[1,0,0]))
roles=['front_left','back_left','back_right','front_right'];font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',21)
canvas=Image.new('RGB',(1536,1275),'#151923');draw=ImageDraw.Draw(canvas)
full=Image.new('RGB',(1536,1275),'#151923');full_draw=ImageDraw.Draw(full)
renders=[]
# Standalone OpenGL contexts are thread-current: never keep two renderers alive
# and alternate calls between them, or both panels may show the last context.
for mesh in meshes:
    renderer=SurfaceRenderer(mesh);images={}
    try:
        for role in roles:
            camera=next(v for v in records if v['role']==role)['current']['camera'];matrix,_,_=camera_matrices(camera['parameters'],camera['center'])
            images[role]=Image.fromarray(np.uint8(np.clip(renderer.render(matrix,512),0,1)*255))
    finally:renderer.close()
    renders.append(images)
for column,role in enumerate(roles):
        camera=next(v for v in records if v['role']==role)['current']['camera'];matrix,_,_=camera_matrices(camera['parameters'],camera['center'])
        image=Image.open(args.before/'references'/f'{role}.png').convert('RGBA')
        images=[image]+[render[role] for render in renders]
        head=select_head(parts[role]);box=np.array(head['box']) if head else np.array([140,45,360,240]);margin=(box[2:]-box[:2])*.20;box=np.r_[box[:2]-margin,box[2:]+margin]
        for row,(label,img) in enumerate(zip(('Referência','Antes','Depois'),images)):
            zoom=img.crop(tuple(np.rint(box).astype(int))).resize((384,384),Image.Resampling.LANCZOS)
            canvas.paste(zoom,(column*384,row*425+40),zoom);draw.text((column*384+8,row*425+9),label+' · '+role,font=font,fill='white')
            scaled=img.resize((384,384),Image.Resampling.LANCZOS);full.paste(scaled,(column*384,row*425+40),scaled);full_draw.text((column*384+8,row*425+9),label+' · '+role,font=font,fill='white')
args.output.parent.mkdir(parents=True,exist_ok=True);canvas.save(args.output);full.save(args.output.with_name(args.output.stem+'-full.png'))
args.output.with_suffix('.json').write_text(json.dumps({'before':args.before.name,'after':args.after.name,'geometry_max_vertex_deviation':deviation,
    'triangles':len(meshes[0].faces),'method':('geometry may differ; fixed evaluation cameras' if args.allow_geometry_change else 'same LOD geometry, same fitted cameras')+'; cropped head details; observed source images are not independent texture validation'}))
print('Saved:',args.output,'geometry deviation:',deviation)
