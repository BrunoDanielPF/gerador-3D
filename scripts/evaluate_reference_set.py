"""Audit one generated GLB against oblique images not used for conditioning."""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np
import trimesh
from PIL import Image,ImageDraw,ImageFont
from app.texturing import fit_reference_camera,SurfaceRenderer
from app.turnaround import CANONICAL_AZIMUTHS

p=argparse.ArgumentParser();p.add_argument('job',type=Path);p.add_argument('--output',type=Path,required=True);args=p.parse_args()
mesh=next(iter(trimesh.load(args.job/'model.glb',force='scene').geometry.values()))
mesh.apply_transform(trimesh.transformations.rotation_matrix(np.pi/2,[1,0,0]))
canvas=Image.new('RGB',(1536,1275),'#151923');draw=ImageDraw.Draw(canvas)
font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',20);records=[]
roles=['front_left','back_left','back_right','front_right']
for column,role in enumerate(roles):
    reference=Image.open(args.job/'references'/f'{role}.png').convert('RGBA')
    camera,matrix=fit_reference_camera(mesh,reference,color_weight=0,azimuth_hint=CANONICAL_AZIMUTHS[role])
    ref=np.asarray(reference.resize((384,384),Image.Resampling.LANCZOS),float)/255
    arrays=[]
    for clay in (False,True):
        renderer=SurfaceRenderer(mesh,clay=clay)
        try:arrays.append(renderer.render(matrix,384))
        finally:renderer.close()
    mask=ref[:,:,3]>.5;pred=arrays[0][:,:,3]>.5;common=mask&pred
    records.append({'role':role,'silhouette_iou':float((mask&pred).sum()/max(1,(mask|pred).sum())),
                    'common_foreground_color_mae':float(np.abs(arrays[0][:,:,:3][common]-ref[:,:,:3][common]).mean()),'camera':camera})
    for row,(label,array) in enumerate([('Referência · '+role,ref),('GLB · textura',arrays[0]),('GLB · forma',arrays[1])]):
        image=Image.fromarray(np.uint8(np.clip(array,0,1)*255));canvas.paste(image,(column*384,row*425+40),image)
        draw.text((column*384+8,row*425+10),label,font=font,fill='white')
report={'job':args.job.name,'conditioning_views':['front','left','back','right'],'evaluated_views':roles,
        'method':'canonical yaw +/-12deg; camera fitted independently to each evaluation silhouette',
        'caveat':'2D diagnostic, not known-camera 3D accuracy; input drawings can differ in pose',
        'mean_silhouette_iou':float(np.mean([r['silhouette_iou'] for r in records])),'views':records}
args.output.parent.mkdir(parents=True,exist_ok=True);canvas.save(args.output)
args.output.with_suffix('.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps({'job':args.job.name,'mean_silhouette_iou':report['mean_silhouette_iou']},indent=2))
