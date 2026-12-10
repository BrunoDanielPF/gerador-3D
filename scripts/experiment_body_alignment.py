"""Cross-validate rear glass/lamp registration on preserved images and geometry."""
import argparse,json,sys,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np,trimesh
from PIL import Image,ImageDraw,ImageFont
from app.body_alignment import rear_landmarks,fit_shared_body_registration
from app.asset_attributes import load_paint_mesh
from app.texturing import SurfaceRenderer,pose_matrix,fit_reference_camera
from app.turnaround import CANONICAL_AZIMUTHS

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('job',type=Path);p.add_argument('--case',required=True);p.add_argument('--detections',type=Path,required=True);p.add_argument('--context',type=Path,required=True);p.add_argument('--camera-cache',type=Path);p.add_argument('--anisotropic',action='store_true');p.add_argument('--output',type=Path,required=True);args=p.parse_args()
    out=args.output;out.mkdir(parents=True,exist_ok=False);folder=args.job
    detections=json.loads(args.detections.read_text(encoding='utf-8'))['cases'][args.case];context=json.loads(args.context.read_text(encoding='utf-8'))['cases'][args.case]
    vehicles=[r for r,v in context.items() if any(d['label']=='a car' and d['score']>=.30 for d in v['raw'])]
    report=dict(job=folder.name,case=args.case,accepted=False,vehicle_roles=vehicles,geometry_changed=False,cameras_changed=False)
    original={name:hashlib.sha256((folder/name).read_bytes()).hexdigest() for name in ('model.glb','model-lod1.glb','model-lod2.glb','metadata.json')}
    def save():
        report['source_assets_unchanged']=all(hashlib.sha256((folder/name).read_bytes()).hexdigest()==value for name,value in original.items())
        (out/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    if len(vehicles)<2:report['reason']='Repeated vehicle context missing.';save();print('ABSTAIN',args.case,flush=True);return
    references={r:Image.open(folder/'references'/f'{r}.png').convert('RGBA') for r in ('back','back_left','back_right')};observations={};reasons={}
    for r,im in references.items():observations[r],reasons[r]=rear_landmarks(im,detections[r]['raw'])
    report['observations']={r:{k:v.tolist() for k,v in o.items()} if o else None for r,o in observations.items()};report['observation_reasons']=reasons
    if not all(observations.values()):report['reason']='Missing or ambiguous visible components.';save();print('ABSTAIN landmarks',args.case,flush=True);return
    mesh=load_paint_mesh(folder/'model.glb');meta=json.loads((folder/'metadata.json').read_text(encoding='utf-8'));matrices={}
    cache=json.loads(args.camera_cache.read_text(encoding='utf-8')) if args.camera_cache else None
    if cache:
        if cache['job']!=folder.name:raise ValueError('Camera cache belongs to another geometry.')
        matrices={r:np.array(cache['matrices'][r]) for r in references}
    else:
        rotation=trimesh.transformations.rotation_matrix(np.pi/2,[1,0,0]);z_up=mesh.copy();z_up.apply_transform(rotation)
        for role in references:
            if role=='back':
                c=meta['reference_cameras'][role];matrices[role]=pose_matrix(c['position'],c['target'],(0,1,0),c['fov'])
            else:
                _,m=fit_reference_camera(z_up,references[role],color_weight=0,azimuth_hint=CANONICAL_AZIMUTHS[role]);matrices[role]=m@rotation
    renderer=SurfaceRenderer(mesh)
    try:surface=renderer.render(matrices['back'],512,positions=True);color=renderer.render(matrices['back'],512)
    finally:renderer.close()
    points={};lift={}
    for name,pixel in observations['back'].items():
        x,y=np.rint(pixel).astype(int)
        # A glass sample must actually hit glass, not a spare occluding the window.
        rgb=color[y,x,:3]
        patch=color[max(0,y-8):y+9,max(0,x-8):x+9,:3]
        red_support=np.mean((patch[:,:,0]-patch[:,:,1]>.30)&(patch[:,:,0]-patch[:,:,2]>.30))
        compatible=(rgb[2]-rgb[0]>.035) if name.startswith('window') else (red_support>.08 and rgb[0]>.55 and rgb[2]<.55)
        lift[name]=dict(surface_hit=bool(surface[y,x,3]>.5),color_compatible=bool(compatible))
        if surface[y,x,3]>.5 and compatible:points[name]=surface[y,x,:3]
    report['lift']=lift
    if len(points)!=4:
        report['reason']='Back-view landmarks did not hit matching visible mesh components.'
        canvas=Image.new('RGB',(1080,460),'#151923');draw=ImageDraw.Draw(canvas);font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',19)
        for col,(role,im) in enumerate(references.items()):
            tile=Image.new('RGB',(512,512),'white');tile.paste(im,mask=im.getchannel('A'));d=ImageDraw.Draw(tile)
            for name,(x,y) in observations[role].items():d.ellipse((x-5,y-5,x+5,y+5),outline='#e72f8b' if not lift[name]['color_compatible'] else '#159c40',width=3)
            canvas.paste(tile.crop((70,205,445,475)).resize((350,252)),(col*360+5,50));draw.text((col*360+5,10),role,font=font,fill='white')
        draw.text((10,335),'ABSTENÇÃO: correspondências não confirmadas na superfície.',font=font,fill='white');draw.text((10,375),'Modelo e pintura preservados; rosa marca componente não confirmado.',font=font,fill='white');canvas.save(out/'landmark-comparison.jpg',quality=95)
        save();print('ABSTAIN lift',args.case,flush=True);return
    forward,fold=fit_shared_body_registration(points,matrices,observations,anisotropic=args.anisotropic);reverse,other=fit_shared_body_registration(points,matrices,observations,'back_right','back_left',anisotropic=args.anisotropic)
    approved_roles=[record['validation_role'] for record in (fold,other) if record['accepted']]
    report.update(accepted=forward is not None and reverse is not None,approved_roles=approved_roles,forward=fold,reverse=other,points={k:v.tolist() for k,v in points.items()},matrices={k:v.tolist() for k,v in matrices.items()},reference_sha256={r:hashlib.sha256((folder/'references'/f'{r}.png').read_bytes()).hexdigest() for r in references},reason='Both reserved folds passed.' if forward is not None and reverse is not None else 'Only individually passing reserved views are eligible for isolated sampling; no model changed.')
    canvas=Image.new('RGB',(1080,620),'#151923');draw=ImageDraw.Draw(canvas);font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',18)
    for col,role in enumerate(references):
        tile=Image.new('RGB',(512,512),'white');tile.paste(references[role],mask=references[role].getchannel('A'));d=ImageDraw.Draw(tile)
        for name,pixel in observations[role].items():
            x,y=pixel;d.ellipse((x-4,y-4,x+4,y+4),outline='#159c40',width=2)
        if role!='back':
            for color,key in [('#e72f8b','baseline_predicted'),('#168ddd','predicted')]:
                for x,y in fold[key][role]:d.rectangle((x-4,y-4,x+4,y+4),outline=color,width=2)
        tile=tile.crop((70,205,445,475)).resize((350,252));canvas.paste(tile,(col*360+5,55));draw.text((col*360+8,10),role,font=font,fill='white')
    draw.text((10,330),'Verde: observado | Rosa: anterior | Azul: candidato local',font=font,fill='white')
    y=370
    for label,record in [('Ajuste esquerda / verificação direita',fold),('Ajuste direita / verificação esquerda',other)]:
        role=record['validation_role'];before=np.mean(record['baseline_errors'][role]);after=np.mean(record['candidate_errors'][role]);draw.text((10,y),f'{label}: {before:.2f} → {after:.2f} px',font=font,fill='white');y+=36
    verdict='ACEITO para ensaio isolado' if report['accepted'] else ('PARCIAL: vista reservada validada: '+', '.join(approved_roles) if approved_roles else 'RECUSADO: projeções e modelo preservados')
    draw.text((10,470),verdict,font=font,fill='white')
    draw.text((10,510),'Centros/regiões aproximados; cores semelhantes não garantem identidade.',font=font,fill='white');canvas.save(out/'landmark-comparison.jpg',quality=95)
    save();print(args.case,report['reason'],flush=True)

if __name__=='__main__':main()
