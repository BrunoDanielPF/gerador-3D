"""Audit reversible sheet preparation and conditional landmark geometry."""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np
from PIL import Image,ImageDraw
from app.sheet_geometry import restore_cell_frames,map_pixels,transform_camera
from app.projection_family import parallel_camera,pair_constraint
from app.surface_anchors import fit_free_feature
from app.head_projection import project_pixels
from scripts.benchmark_stage_quality import CASES,ROLES
from scripts.experiment_projective_bands import sha,save

ANGLES=dict(front=0,left=90,right=270,front_left=45,front_right=315)


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=False)
    annotation_path=ROOT/'docs/annotations/head-landmarks-v1.json';annotations=json.loads(annotation_path.read_text());manifest=dict(status='running',input_sha256={str(annotation_path):sha(annotation_path)},code_sha256={p:sha(ROOT/p) for p in ('app/sheet_geometry.py','scripts/audit_sheet_coordinates.py','app/projection_family.py')},new_inferences=0,applied_to_production=False,limitation='Reverses recorded preparation, not drawing inconsistencies. Parallel cameras are uncalibrated hypotheses and annotations are assisted identities. No shape or paint changed.')
    save(args.output/'manifest.json',manifest);results={}
    for case,ident in CASES.items():
        folder=ROOT/'data/models'/ident;metadata_path=folder/'references/references.json';metadata=json.loads(metadata_path.read_text());stage_path=ROOT/'data/experiments/stage-quality-v4'/case/'report.json';stage=json.loads(stage_path.read_text());source=folder/'source.png'
        if sha(source)!=metadata['source_sha256']:raise ValueError('Sheet source drift.')
        for path,digest in stage['input_sha256'].items():
            if sha(ROOT/path)!=digest:raise ValueError('Control drift.')
        for path in [source,metadata_path,stage_path,*[folder/'references'/f'{r}.png' for r in ROLES]]:manifest['input_sha256'][str(path)]=sha(path)
        images={r:Image.open(folder/'references'/f'{r}.png').convert('RGBA') for r in ROLES};cells,inverses,provenance=restore_cell_frames(images,metadata);out=args.output/case;out.mkdir();canvases={};affines={};replays={}
        for view in metadata['views']:
            role=view['role'];cell=cells[role];offset=(np.array([512,512])-cell.size)//2
            if np.any(offset<0):raise ValueError('This audit requires source cells fitting 512px without resampling.')
            image=Image.new('RGBA',(512,512));image.paste(cell,tuple(offset));canvases[role]=image;image.save(out/f'{role}.png');affine=np.eye(3);affine[:2,2]=offset;affines[role]=affine@inverses[role]
            cw,ch=provenance[role]['crop_size'];px,py=provenance[role]['padding'];replay=Image.new('RGBA',(512,512));crop=cell.crop(tuple(view['foreground_bbox_in_cell']))
            if crop.size!=(cw,ch):crop=crop.resize((cw,ch),Image.Resampling.LANCZOS)
            replay.paste(crop,(px,py));replays[role]=dict(rgba_exact=bool(np.array_equal(replay,images[role])),alpha_pixels_before=int((np.array(images[role])[:,:,3]>128).sum()),alpha_pixels_after=int((np.array(image)[:,:,3]>128).sum()))
        cases=annotations['cases'][case];families={};invariance=[]
        for name in ('prepared_parallel','restored_parallel','restored_existing_cameras'):
            views={};observations={}
            for role,angle in ANGLES.items():
                restored=name!='prepared_parallel';matrix=np.array(stage['fixed_matrices'][role]) if name=='restored_existing_cameras' else parallel_camera(angle)
                if name=='restored_existing_cameras':matrix=transform_camera(matrix,affines[role])
                views[role]=dict(matrix=matrix,position=stage['baseline_camera_records'][role]['position'] if name=='restored_existing_cameras' else [10*np.sin(np.radians(angle)),0,10*np.cos(np.radians(angle))],scale=512)
                points=cases['views'].get(role,{}).get('points',{});observations[role]={label:(map_pixels([pixel],affines[role])[0] if restored else np.array(pixel,float)) for label,pixel in points.items()}
            pairs=[];tracks={}
            for role in ('left','right','front_left','front_right'):
                for label,a in observations['front'].items():
                    if label in observations[role]:pairs.append(dict(role=role,label=label,**pair_constraint(views['front']['matrix'],views[role]['matrix'],a,observations[role][label])))
            for label in observations['front']:
                train=[dict(role=r,pixel=observations[r][label].tolist()) for r in ('front','left','right') if label in observations[r]];fit=fit_free_feature(views,train);held=[]
                if 'point' in fit:
                    for role in ('front_left','front_right'):
                        if label in observations[role]:held.append(dict(role=role,pixels=float(np.linalg.norm(project_pixels([fit['point']],views[role]['matrix'])[0]-observations[role][label]))))
                tracks[label]=dict(training=fit,reserved=held)
            errors=[p['pixels'] for track in tracks.values() for p in track['reserved']];families[name]=dict(tracks=tracks,pairs=pairs,reserved_median_pixels=float(np.median(errors)) if errors else None,training_conflicts=sum(p['uncertainty_boxes_conflict'] for p in pairs if p['role'] in ('left','right')),reserved_conflicts=sum(p['uncertainty_boxes_conflict'] for p in pairs if p['role'] in ('front_left','front_right')))
        probe=np.array([[0,0,0],[.1,.2,.3],[-.2,.1,-.1]])
        for role in ROLES:
            camera=np.array(stage['fixed_matrices'][role]);predicted=project_pixels(probe,transform_camera(camera,affines[role]));expected=map_pixels(project_pixels(probe,camera),affines[role]);invariance.append(float(np.max(np.abs(predicted-expected))))
        sheet=Image.new('RGBA',(512*4,512*2),(240,235,225,255))
        for i,role in enumerate(ROLES):sheet.alpha_composite(canvases[role],(i%4*512,i//4*512))
        sheet.convert('RGB').save(out/'restored-sheet.jpg',quality=93)
        results[case]=dict(provenance=provenance,replay=replays,maximum_camera_conjugation_error_pixels=max(invariance),families=families,prepared_to_restored={r:a.tolist() for r,a in affines.items()},all_legacy_inverse_exact=all(v['rgba_exact'] for v in replays.values()))
        print(case,'EXACT',results[case]['all_legacy_inverse_exact'],[(n,f['reserved_median_pixels']) for n,f in families.items()],flush=True);save(out/'report.json',results[case]);save(args.output/'summary.json',results)
    manifest.update(status='completed',source_unchanged=all(sha(ROOT/p)==d for p,d in manifest['input_sha256'].items()));save(args.output/'manifest.json',manifest)


if __name__=='__main__':main()
