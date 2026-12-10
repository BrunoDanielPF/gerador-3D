"""Audit real exports against eight references, including held-out oblique views."""
import argparse,json,sys,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np,trimesh
from PIL import Image,ImageDraw,ImageFont
from app.texturing import fit_reference_camera,SurfaceRenderer
from app.turnaround import CANONICAL_AZIMUTHS


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('job',type=Path);parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--case',type=Path,help='Optional registered image identity and semantic abstention checks.')
    args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=True)
    meta=json.loads((args.job/'metadata.json').read_text(encoding='utf-8'))
    original=next(iter(trimesh.load(args.job/'model.glb',force='scene',process=False).geometry.values()))
    mesh=original.copy(include_cache=True);mesh.apply_transform(trimesh.transformations.rotation_matrix(np.pi/2,[1,0,0]))
    report=dict(job=args.job.name,method='Independent camera fitting per view, canonical yaw constrained; not known-camera ground truth.',views=[],lods=[])
    for index,lod in enumerate(meta['lods']):
        geometry=next(iter(trimesh.load(args.job/lod['file'],force='scene',process=False).geometry.values())).copy()
        geometry.merge_vertices(merge_tex=True,merge_norm=True)
        report['lods'].append(dict(file=lod['file'],triangles=len(geometry.faces),closed=bool(geometry.is_watertight),oriented=bool(geometry.is_winding_consistent),budget=max(100,meta['settings']['triangles']//(2**index))))
    display=('front','front_left','back','back_left')
    canvas=Image.new('RGB',(1080,1620),'#151923');draw=ImageDraw.Draw(canvas)
    font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',22)
    draw.text((15,12),'Referência | modelo sem iluminação | geometria',font=font,fill='white')
    for role,azimuth in CANONICAL_AZIMUTHS.items():
        reference=Image.open(args.job/'references'/f'{role}.png').convert('RGBA')
        camera,matrix=fit_reference_camera(mesh,reference,color_weight=0,azimuth_hint=azimuth)
        rendered=[]
        for clay in (False,True):
            renderer=SurfaceRenderer(mesh,clay=clay)
            try:rendered.append(renderer.render(matrix,512))
            finally:renderer.close()
        ref=np.asarray(reference.resize((512,512),Image.Resampling.LANCZOS),float)/255
        observed=ref[:,:,3]>.5;predicted=rendered[0][:,:,3]>.5;common=observed&predicted
        report['views'].append(dict(role=role,held_out=role not in ('front','left','back','right'),
            silhouette_iou=float((observed&predicted).sum()/max(1,(observed|predicted).sum())),
            color_mae_common=float(np.abs(ref[common,:3]-rendered[0][common,:3]).mean()) if common.any() else None,camera=camera))
        if role in display:
            row=display.index(role);y=55+row*390
            draw.text((15,y),role+(' · reservada' if role not in ('front','back','left','right') else ''),font=font,fill='white')
            images=[reference,*[Image.fromarray(np.uint8(np.clip(r,0,1)*255),'RGBA') for r in rendered]]
            for col,image in enumerate(images):
                image=image.resize((350,350),Image.Resampling.LANCZOS);tile=Image.new('RGB',image.size,'#eee9df');tile.paste(image,mask=image.getchannel('A'));canvas.paste(tile,(col*360+5,y+31))
    report['head_refinement_applied']=bool(meta.get('head_alignment',{}).get('applied'))
    report['wheel_refinement_applied']=bool(meta.get('wheel_structure',{}).get('applied'))
    if args.case:
        case=json.loads(args.case.read_text(encoding='utf-8'));source=Image.open(args.job/'source.png').convert('RGBA')
        report['case_id']=case['case_id'];report['manual_review']=case['manual_review']
        report['case_checks']=dict(source_identity=hashlib.sha256(source.tobytes()).hexdigest()==case['rgba_sha256'] and list(source.size)==case['size'],
            view_order=meta['settings'].get('reference_roles')==case['reference_roles'],
            lods_closed_and_budgeted=all(lod['closed'] and lod['oriented'] and lod['triangles']<=lod['budget'] for lod in report['lods']),
            head_abstention=report['head_refinement_applied']==case['expected_head_refinement'],
            wheel_abstention=report['wheel_refinement_applied']==case['expected_wheel_refinement'])
    report['limitations']='Contours and unlit RGB do not evaluate internal depth, semantic parts or physical material. Held-out views belong to the same supplied sheet.'
    for held,label in ((False,'conditioning'),(True,'held_out')):
        rows=[row for row in report['views'] if row['held_out']==held]
        report[label+'_mean_iou']=float(np.mean([row['silhouette_iou'] for row in rows]))
    (args.output/'audit.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    canvas.save(args.output/'comparison-mobile.jpg',quality=94)
    print(json.dumps({key:report[key] for key in ('job','lods','conditioning_mean_iou','held_out_mean_iou','head_refinement_applied','wheel_refinement_applied')},indent=2))
    if report.get('case_checks') and not all(report['case_checks'].values()):raise SystemExit('Registered case contract failed; inspect audit.json.')


if __name__=='__main__':main()
