"""No-fit camera-family diagnostic; never promotes a camera from point agreement alone."""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np
from app.projection_family import parallel_camera,pair_constraint
from app.surface_anchors import fit_free_feature
from app.head_projection import project_pixels
from scripts.benchmark_stage_quality import CASES
from scripts.experiment_projective_bands import sha,save

ANGLES=dict(front=0,left=90,right=270,front_left=45,front_right=315)


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=False)
    annotations_path=ROOT/'docs/annotations/head-landmarks-v1.json';annotations=json.loads(annotations_path.read_text(encoding='utf-8'))
    manifest=dict(status='running',input_sha256={str(annotations_path):sha(annotations_path)},code_sha256={p:sha(ROOT/p) for p in ('app/projection_family.py','app/surface_anchors.py','scripts/audit_projection_families.py')},
        families=['existing_perspective','canonical_parallel'],camera_fit=False,shape_edit=False,paint_edit=False,
        known_development_cases=True,applied_to_production=False,
        limitation='Canonical parallel cameras are an uncalibrated hypothesis, not a verified replacement. Shared scale and center; no silhouette, visibility or anatomical-relief approval.')
    summary={}
    for case,ident in CASES.items():
        path=ROOT/'data/experiments/stage-quality-v4'/case/'report.json';frozen=json.loads(path.read_text(encoding='utf-8'));manifest['input_sha256'][str(path)]=sha(path)
        annotation=annotations['cases'][case];families={}
        for family in manifest['families']:
            views={}
            for role,angle in ANGLES.items():
                theta=np.radians(angle)
                views[role]=dict(matrix=np.asarray(frozen['fixed_matrices'][role]) if family=='existing_perspective' else parallel_camera(angle),
                    position=frozen['baseline_camera_records'][role]['position'] if family=='existing_perspective' else [10*np.sin(theta),0,10*np.cos(theta)],scale=512)
            pairs=[];tracks={}
            for role,view in annotation['views'].items():
                ref=ROOT/'data/models'/ident/'references'/f'{role}.png'
                if sha(ref)!=view['reference_sha256']:raise ValueError('Annotation reference drift.')
                manifest['input_sha256'][str(ref)]=sha(ref)
                if role=='front':continue
                for label,pixel in view['points'].items():
                    if label not in annotation['views']['front']['points']:continue
                    result=pair_constraint(views['front']['matrix'],views[role]['matrix'],annotation['views']['front']['points'][label],pixel)
                    pairs.append(dict(role=role,label=label,split='training' if role in ('left','right') else 'reserved',**result))
            for label in annotation['views'].get('front',{}).get('points',{}):
                train=[dict(role=r,pixel=v['points'][label]) for r,v in annotation['views'].items() if r in ('front','left','right') and label in v['points']]
                fit=fit_free_feature(views,train);held=[]
                if 'point' in fit:
                    for role in ('front_left','front_right'):
                        pixel=annotation['views'].get(role,{}).get('points',{}).get(label)
                        if pixel is not None:held.append(dict(role=role,pixels=float(np.linalg.norm(project_pixels([fit['point']],views[role]['matrix'])[0]-pixel))))
                tracks[label]=dict(training=fit,reserved=held)
            held=[p['pixels'] for t in tracks.values() for p in t['reserved']]
            families[family]=dict(pairs=pairs,tracks=tracks,reserved_median_pixels=float(np.median(held)) if held else None,
                training_pair_conflicts=sum(p['uncertainty_boxes_conflict'] for p in pairs if p['split']=='training'),
                reserved_pair_conflicts=sum(p['uncertainty_boxes_conflict'] for p in pairs if p['split']=='reserved'))
        summary[case]=families;print(case,[(k,r['training_pair_conflicts'],r['reserved_pair_conflicts'],r['reserved_median_pixels']) for k,r in families.items()],flush=True)
    manifest.update(status='completed',source_unchanged=all(sha(ROOT/p)==d for p,d in manifest['input_sha256'].items()));save(args.output/'manifest.json',manifest);save(args.output/'summary.json',summary)


if __name__=='__main__':main()
