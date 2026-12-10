"""Test photometric pose ambiguity in held-out views; never relabel input or edit meshes."""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np,trimesh
from PIL import Image,ImageDraw,ImageFont
from app.texturing import fit_reference_camera,SurfaceRenderer
from app.turnaround import CANONICAL_AZIMUTHS

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('job',type=Path);parser.add_argument('--output',type=Path,required=True)
args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=True)
mesh=next(iter(trimesh.load(args.job/'model.glb',force='scene',process=False).geometry.values())).copy(include_cache=True)
mesh.apply_transform(trimesh.transformations.rotation_matrix(np.pi/2,[1,0,0]))
records=[];canvas=Image.new('RGB',(1080,1220),'#151923');draw=ImageDraw.Draw(canvas);font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',18)
for col,label in enumerate(('Referência','Só contorno','Contorno + cor','Lado oposto + cor')):draw.text((col*270+5,10),label,font=font,fill='white')
for row,role in enumerate(('front_left','back_left','back_right','front_right')):
    reference=Image.open(args.job/'references'/f'{role}.png').convert('RGBA');ref=np.asarray(reference.resize((384,384),Image.Resampling.LANCZOS),float)/255
    poses=[];images=[reference]
    for label,hint,weight in (('silhouette',CANONICAL_AZIMUTHS[role],0),('same_side_color',CANONICAL_AZIMUTHS[role],.45),('opposite_side_color',(540-CANONICAL_AZIMUTHS[role])%360,.45)):
        camera,matrix=fit_reference_camera(mesh,reference,color_weight=weight,azimuth_hint=hint)
        renderer=SurfaceRenderer(mesh)
        try:r=renderer.render(matrix,384)
        finally:renderer.close()
        mask=ref[:,:,3]>.5;pred=r[:,:,3]>.5;common=mask&pred
        poses.append(dict(label=label,iou=float((mask&pred).sum()/max(1,(mask|pred).sum())),color_mae=float(np.abs(ref[common,:3]-r[common,:3]).mean()),camera=camera))
        images.append(Image.fromarray(np.uint8(np.clip(r,0,1)*255),'RGBA'))
    best=min(poses,key=lambda v:v['color_mae']);base=poses[0]
    suspected=best['label']!=base['label'] and best['iou']>=base['iou']-.03 and best['color_mae']<base['color_mae']*.8
    records.append(dict(role=role,suspected_pose_ambiguity=suspected,candidates=poses))
    draw.text((5,40+row*290),role,font=font,fill='white')
    for col,image in enumerate(images):
        image=image.resize((265,250));tile=Image.new('RGB',image.size,'#eee9df');tile.paste(image,mask=image.getchannel('A'));canvas.paste(tile,(col*270,65+row*290))
report=dict(job=args.job.name,applied_to_production=False,views=records,
    limitation='Color depends on the existing bake and illumination. Alternate poses indicate ambiguity, not proof that a user label is wrong. No mesh, reference order or production camera is changed.')
(args.output/'orientation.json').write_text(json.dumps(report,indent=2),encoding='utf-8');canvas.save(args.output/'comparison-mobile.jpg',quality=94)
print(json.dumps([dict(role=r['role'],suspected=r['suspected_pose_ambiguity'],poses=[dict(label=p['label'],iou=round(p['iou'],3),color_mae=round(p['color_mae'],3),elevation=round(p['camera']['parameters'][1],2)) for p in r['candidates']]) for r in records],indent=2))
