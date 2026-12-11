"""Check the same guarded depth field on frozen multiview production masters."""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np,trimesh
from PIL import Image
from app.projective_bands import ProjectiveBands
from app.projective_selection import select_training_safe
from app.master_benchmark import compare_geometry
from app.stage_quality import silhouette_metrics
from app.texturing import SurfaceRenderer
from app.generation_lock import run_exclusive
from scripts.experiment_projective_bands import fit_bands,sha,save,TRAIN,RESERVED
from scripts.benchmark_stage_quality import CASES,ROLES,board,rgba_image


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=False)
    manifest=dict(status='running',input_sha256={},code_sha256={p:sha(ROOT/p) for p in ('scripts/experiment_dense_bands.py','scripts/experiment_projective_bands.py','app/projective_bands.py','app/projective_selection.py','app/master_benchmark.py')},
        source='Frozen multiview model-high.glb controls; no new neural inference.',training_roles=list(TRAIN),reserved_roles=list(RESERVED),
        known_development_cases=True,applied_to_production=False,ladder=[.5,.25,.125,.0625],
        limitation='Cameras prepared using known references; no physical-depth ground truth or unseen-case validation.')
    save(args.output/'manifest.json',manifest);summary={}
    for case,ident in CASES.items():
        out=args.output/case;out.mkdir();camera_path=ROOT/'data/experiments/stage-quality-v4'/case/'report.json'
        control=json.loads(camera_path.read_text(encoding='utf-8'))
        hashes={**control['input_sha256'],str(camera_path):sha(camera_path)}
        if any(sha(ROOT/p)!=d for p,d in hashes.items()):raise ValueError('Source drift.')
        manifest['input_sha256'].update(hashes)
        mesh=trimesh.load(ROOT/'data/models'/ident/'model-high.glb',force='mesh',process=False)
        matrices={r:np.asarray(m) for r,m in control['fixed_matrices'].items()}
        refs={r:Image.open(ROOT/'data/models'/ident/'references'/f'{r}.png').convert('RGBA') for r in ROLES}
        field=ProjectiveBands(matrices['front'],control['baseline_camera_records']['front']['position'],mesh.bounds)
        def evaluate(candidate,roles):
            renderer=SurfaceRenderer(candidate,clay=True);metrics={};images={}
            try:
                for role in roles:
                    rgba=renderer.render(matrices[role],512);metrics[role]=silhouette_metrics(np.asarray(refs[role])[:,:,3]>128,rgba[:,:,3]>.5);images[role]=rgba_image(rgba)
            finally:renderer.close()
            return metrics,images
        baseline,base_images=evaluate(mesh,ROLES)
        coefficients,fit=fit_bands(mesh,field,matrices,refs)
        candidate,geometry,selection=select_training_safe(mesh,field,coefficients,lambda candidate:evaluate(candidate,TRAIN)[0],{r:baseline[r] for r in TRAIN})
        metrics,images=evaluate(candidate,ROLES);candidate.export(out/'candidate.glb')
        decision=compare_geometry(baseline,metrics,RESERVED)
        stable=all(metrics[r]['valid'] and metrics[r]['iou']>=baseline[r]['iou']-.005 and metrics[r]['contour_pixels']<=baseline[r]['contour_pixels']*1.05 for r in ROLES)
        front_equal=all(metrics['front'][k]==baseline['front'][k] for k in ('iou','contour_pixels','rendered_pixels'))
        decision.update(all_eight_views_stable=stable,frontal_statistics_equal=front_equal,accepted=bool(selection['selected'] and decision['accepted'] and stable and front_equal),global_promotion=False)
        report=dict(fit=fit,selection=selection,geometry=geometry,baseline=baseline,metrics=metrics,decision=decision,
            source_unchanged=all(sha(ROOT/p)==d for p,d in hashes.items()),applied_to_final_model=False)
        summary[case]=report;save(out/'report.json',report);save(args.output/'summary.json',summary)
        board(out/'comparison.jpg',[('reference','Referencia'),('base','Mestre multivista'),('candidate','Faixas com guarda')],('front','front_left','back_right'),dict(base=base_images,candidate=images),refs)
        print(case,'strength',selection['effective_strength'],'mean',decision['before']['mean_contour_pixels'],'->',decision['after']['mean_contour_pixels'],'accepted',decision['accepted'],flush=True)
    manifest.update(status='completed',source_unchanged=all(sha(ROOT/p)==d for p,d in manifest['input_sha256'].items()));save(args.output/'manifest.json',manifest)


if __name__=='__main__':run_exclusive(main)
