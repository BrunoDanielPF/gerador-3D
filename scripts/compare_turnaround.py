"""Directional silhouette audit; oblique references excluded from shape conditioning."""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np
import trimesh
from PIL import Image,ImageDraw,ImageFont
from app.texturing import fit_reference_camera,SurfaceRenderer
from app.turnaround import CANONICAL_AZIMUTHS
p=argparse.ArgumentParser();p.add_argument('--single',type=Path,required=True);p.add_argument('--multi',type=Path,required=True)
p.add_argument('--references',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
p.add_argument('--reference-revision',action='store_true',help='Compare two four-view generations against the revised input, instead of one vs four views.')
args=p.parse_args();keys=('previous','current') if args.reference_revision else ('one_view','four_views')
meshes=[]
for path in (args.single,args.multi):
    mesh=next(iter(trimesh.load(path,force='scene').geometry.values()));mesh.apply_transform(trimesh.transformations.rotation_matrix(np.pi/2,[1,0,0]));meshes.append(mesh)
held=['front_left','back_left','back_right','front_right'];canvas=Image.new('RGB',(1536,4*425),'#151923');draw=ImageDraw.Draw(canvas)
font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',20);records=[]
for role,azimuth in CANONICAL_AZIMUTHS.items():
    reference=Image.open(args.references/f'{role}.png').convert('RGBA');record={'role':role,'held_out':role in held}
    rendered=[]
    for label,mesh in zip(keys,meshes):
        camera,matrix=fit_reference_camera(mesh,reference,color_weight=0,azimuth_hint=azimuth)
        renderer=SurfaceRenderer(mesh,clay=True)
        try:clay=renderer.render(matrix,384)
        finally:renderer.close()
        renderer=SurfaceRenderer(mesh)
        try:color=renderer.render(matrix,384)
        finally:renderer.close()
        ref=np.asarray(reference.resize((384,384),Image.Resampling.LANCZOS),float)/255
        mask=ref[:,:,3]>.5;pred=clay[:,:,3]>.5;common=mask&pred
        record[label]={'silhouette_iou':float((mask&pred).sum()/max(1,(mask|pred).sum())),
                       'camera':camera,'triangles':len(mesh.faces)}
        record[label]['common_foreground_color_mae']=float(np.abs(color[:,:,:3][common]-ref[:,:,:3][common]).mean())
        rendered.append((clay,color))
    records.append(record)
    if role in held:
        column=held.index(role);x=column*384
        ref=reference.resize((384,384),Image.Resampling.LANCZOS);canvas.paste(ref,(x,40),ref)
        draw.text((x+8,9),'Ref. reservada: '+role,font=font,fill='white')
        rows=[('Anterior · textura',rendered[0][1]),('Atual · textura',rendered[1][1]),('Atual · forma',rendered[1][0])] if args.reference_revision else [('Uma vista · forma',rendered[0][0]),('Quatro vistas · forma',rendered[1][0]),('Quatro vistas · textura',rendered[1][1])]
        for row,(label,array) in enumerate(rows,1):
            image=Image.fromarray(np.uint8(np.clip(array,0,1)*255));canvas.paste(image,(x,row*425+40),image)
            draw.text((x+8,row*425+9),label,font=font,fill='white')
summary={}
for group in ('conditioning','held_out'):
    selection=[r for r in records if r['held_out']==(group=='held_out')]
    summary[group]={label:float(np.mean([r[label]['silhouette_iou'] for r in selection])) for label in keys}
report={'method':'same model, seed, steps and budget; canonical yaw constrained +/-12deg; camera fitted per image/mesh',
        'caveat':'diagnostic silhouettes, not known-camera ground truth or a global 3D accuracy score',
        'comparison':'reference revision; same revised target for both models; artwork changes do not isolate pose alone' if args.reference_revision else 'one vs four conditioning views',
        'summary':summary,'views':records}
args.output.parent.mkdir(parents=True,exist_ok=True);canvas.save(args.output);args.output.with_suffix('.json').write_text(json.dumps(report,indent=2))
print(json.dumps(summary,indent=2))
