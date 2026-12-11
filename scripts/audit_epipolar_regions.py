"""Audit assisted cross-view identities independently of mesh and paint."""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from app.epipolar_audit import audit_pair
from scripts.experiment_projective_bands import sha,save
from scripts.benchmark_stage_quality import CASES


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=False)
    path=ROOT/'docs/annotations/head-landmarks-v1.json';annotations=json.loads(path.read_text(encoding='utf-8'))
    manifest=dict(status='running',input_sha256={str(path):sha(path)},code_sha256={p:sha(ROOT/p) for p in ('app/epipolar_audit.py','scripts/audit_epipolar_regions.py')},
        uncertainty_box_pixels=2,conditional_on_cameras_and_assisted_identity=True,
        camera_refit=False,geometry_changed=False,painting_changed=False,applied_to_production=False,
        known_development_cases=True,selection_using_reserved=False)
    save(args.output/'manifest.json',manifest);summary={};font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',18)
    for case,ident in CASES.items():
        out=args.output/case;out.mkdir();camera_path=ROOT/'data/experiments/stage-quality-v4'/case/'report.json'
        control=json.loads(camera_path.read_text(encoding='utf-8'));manifest['input_sha256'][str(camera_path)]=sha(camera_path)
        eye=control['baseline_camera_records']['front']['position'];matrices=control['fixed_matrices']
        annotation=annotations['cases'][case];pairs=[]
        for role,view in annotation['views'].items():
            ref=ROOT/'data/models'/ident/'references'/f'{role}.png'
            if sha(ref)!=view['reference_sha256']:raise ValueError('Annotation reference drift.')
            manifest['input_sha256'][str(ref)]=sha(ref)
            if role=='front':continue
            for label,pixel in view['points'].items():
                front=annotation['views']['front']['points'].get(label)
                if front is None:continue
                result=audit_pair(matrices['front'],eye,matrices[role],front,pixel,2)
                pairs.append(dict(label=label,role=role,front_pixel=front,side_pixel=pixel,
                    split='training' if role in ('left','right') else 'reserved',**result))
        report=dict(source=ident,pairs=pairs,face_present=annotation['face_present'])
        for split in ('training','reserved'):
            selected=[p for p in pairs if p['split']==split]
            report[split]=dict(pairs=len(selected),uncertainty_conflicts=sum(p['uncertainty_boxes_conflict'] for p in selected),
                median_nominal_gap_pixels=float(np.median([p['nominal_distance_pixels'] for p in selected])) if selected else None)
        summary[case]=report;save(out/'report.json',report);save(args.output/'summary.json',summary)
        if pairs:
            roles=('left','right');canvas=Image.new('RGB',(1000,560),'#151923');draw=ImageDraw.Draw(canvas)
            draw.text((10,6),'Linhas: projecoes possiveis | marcacoes: verde compativel, vermelho conflito ±2px',font=font,fill='white')
            for i,role in enumerate(roles):
                reference=Image.open(ROOT/'data/models'/ident/'references'/f'{role}.png').convert('RGBA')
                image=Image.new('RGB',reference.size,'#eee9df');image.paste(reference,mask=reference.getchannel('A'));painter=ImageDraw.Draw(image)
                for pair in [p for p in pairs if p['role']==role]:
                    a,b,c=pair['normalized_epipolar_line'];color='#e94b62' if pair['uncertainty_boxes_conflict'] else '#008c73'
                    if abs(b)>1e-8:painter.line((0,-c/b,511,-(c+a*511)/b),fill=color,width=1)
                    elif abs(a)>1e-8:painter.line((-c/a,0,-c/a,511),fill=color,width=1)
                    x,y=pair['side_pixel'];painter.rectangle((x-2,y-2,x+2,y+2),outline=color,width=1)
                mask_path=ROOT/'data/experiments/head-bundles-v1'/case/'masks'/f'{role}.png'
                mask=Image.open(mask_path).convert('L');manifest['input_sha256'][str(mask_path)]=sha(mask_path)
                x0,y0,x1,y1=mask.getbbox();margin=max(x1-x0,y1-y0)*.2
                image=image.crop((x0-margin,y0-margin,x1+margin,y1+margin))
                scale=min(480/image.width,480/image.height)
                image=image.resize((round(image.width*scale),round(image.height*scale)),Image.Resampling.LANCZOS)
                canvas.paste(image,(10+i*500,65));draw.text((10+i*500,35),role,font=font,fill='white')
            canvas.save(out/'epipolar.jpg',quality=94)
        print(case,report['training'],report['reserved'],flush=True)
    manifest.update(status='completed',source_unchanged=all(sha(ROOT/p)==d for p,d in manifest['input_sha256'].items()));save(args.output/'manifest.json',manifest)


if __name__=='__main__':main()
