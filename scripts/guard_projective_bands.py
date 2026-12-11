"""Evaluate fixed geometry/training backtracking on all four cases and three fits."""
import argparse
import json
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT))
import numpy as np
import trimesh
from PIL import Image
from app.projective_bands import ProjectiveBands
from app.projective_selection import select_training_safe
from app.master_benchmark import compare_geometry
from app.stage_quality import silhouette_metrics
from app.texturing import SurfaceRenderer
from app.generation_lock import run_exclusive
from scripts.experiment_projective_bands import sha,save,TRAIN,RESERVED
from scripts.benchmark_stage_quality import CASES,ROLES,board,rgba_image


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--parent',type=Path,required=True)
    parser.add_argument('--stress',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=False)
    inputs={};codes={}
    for folder in (args.parent,args.stress):
        manifest=json.loads((folder/'manifest.json').read_text(encoding='utf-8'))
        if manifest['status']!='completed' or not manifest['source_unchanged']:raise ValueError('Completed controls required.')
        inputs.update(manifest['input_sha256']);codes.update(manifest['code_sha256'])
        for name in ('manifest.json','summary.json'):inputs[str(folder/name)]=sha(folder/name)
    for name,digest in {**inputs,**codes}.items():
        if sha(ROOT/name)!=digest:raise ValueError('Input/code drift: '+name)
    manifest=dict(status='running',input_sha256=inputs,code_sha256={**codes,**{name:sha(ROOT/name) for name in ('app/projective_selection.py','scripts/guard_projective_bands.py')}},
        ladder=[.5,.25,.125,.0625],selection_roles=list(TRAIN),reserved_roles=list(RESERVED),
        selection='First geometry-safe step improving mean training IoU without per-cardinal regression beyond fixed limits.',
        known_development_cases=True,applied_to_production=False,new_neural_inference=False,
        reference_perturbations=['original','erode_2px','dilate_2px'],
        limitation='Guard uses original training masks even for uncertainty refits. Not unseen-case validation or self-intersection certification.')
    save(args.output/'manifest.json',manifest)
    controls=json.loads((args.parent/'summary.json').read_text(encoding='utf-8'))
    stresses=json.loads((args.stress/'summary.json').read_text(encoding='utf-8'))
    parent=json.loads((args.parent/'manifest.json').read_text(encoding='utf-8'))
    masters=(ROOT/parent['parent']).parent
    summary={}
    for case,ident in CASES.items():
        out=args.output/case;out.mkdir()
        mesh=trimesh.load(masters/case/'triposr-single/native-aligned.glb',force='mesh',process=False)
        control=json.loads((ROOT/'data/experiments/stage-quality-v4'/case/'report.json').read_text(encoding='utf-8'))
        matrices={r:np.asarray(m) for r,m in control['fixed_matrices'].items()}
        refs={r:Image.open(ROOT/'data/models'/ident/'references'/f'{r}.png').convert('RGBA') for r in ROLES}
        field=ProjectiveBands(matrices['front'],control['baseline_camera_records']['front']['position'],mesh.bounds)
        baseline=controls[case]['variants']['base']['metrics']
        def evaluate(candidate,roles):
            renderer=SurfaceRenderer(candidate,clay=True);metrics={};images={}
            try:
                for role in roles:
                    rgba=renderer.render(matrices[role],512)
                    metrics[role]=silhouette_metrics(np.asarray(refs[role])[:,:,3]>128,rgba[:,:,3]>.5)
                    images[role]=rgba_image(rgba)
            finally:renderer.close()
            return metrics,images
        _,base_images=evaluate(mesh,ROLES)
        images={'base':base_images};report=dict(variants={},applied_to_final_model=False)
        fits={'original':controls[case]['fit'],**{k:v['fit'] for k,v in stresses[case].items()}}
        for key,fit in fits.items():
            candidate,geometry,selection=select_training_safe(mesh,field,fit['coefficients'],
                lambda candidate:evaluate(candidate,TRAIN)[0],{r:baseline[r] for r in TRAIN})
            candidate.export(out/f'{key}.glb')
            metrics,images[key]=evaluate(candidate,ROLES)
            decision=compare_geometry(baseline,metrics,RESERVED)
            stable=all(metrics[r]['valid'] and metrics[r]['iou']>=baseline[r]['iou']-.005
                and metrics[r]['contour_pixels']<=baseline[r]['contour_pixels']*1.05 for r in ROLES)
            front_equal=all(metrics['front'][k]==baseline['front'][k] for k in ('iou','contour_pixels','rendered_pixels'))
            decision.update(all_eight_views_stable=stable,frontal_statistics_equal=front_equal,
                accepted=bool(selection['selected'] and decision['accepted'] and stable and front_equal),global_promotion=False)
            report['variants'][key]=dict(fit=fit,selection=selection,geometry=geometry,metrics=metrics,decision=decision)
            print(case,key,'strength',selection['effective_strength'],'mean',round(decision['after']['mean_contour_pixels'],4),'accepted',decision['accepted'],flush=True)
        report['all_refits_passed']=all(v['decision']['accepted'] for v in report['variants'].values())
        report['source_unchanged']=all(sha(ROOT/name)==digest for name,digest in control['input_sha256'].items())
        summary[case]=report;save(out/'report.json',report);save(args.output/'summary.json',summary)
        board(out/'comparison.jpg',[('reference','Referencia'),('base','Controle'),('original','Faixas: original'),('dilate_2px','Mascara +2px: guarda')],('front','front_left','back_right'),images,refs)
    manifest.update(status='completed',source_unchanged=all(sha(ROOT/name)==digest for name,digest in inputs.items()))
    save(args.output/'manifest.json',manifest)


if __name__=='__main__':run_exclusive(main)
