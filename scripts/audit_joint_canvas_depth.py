"""Secondary known-surface audit; never treat an original drawing as 3D ground truth."""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np,trimesh
from scipy.ndimage import binary_erosion
from app.texturing import SurfaceRenderer
from app.generation_lock import run_exclusive
from scripts.benchmark_stage_quality import ROLES
from scripts.experiment_projective_bands import sha,save

RESERVED=('front_left','back_left','back_right','front_right')


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--experiment',type=Path,required=True);parser.add_argument('--controls',type=Path,required=True);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    parent=json.loads((args.experiment/'manifest.json').read_text(encoding='utf-8'))
    if parent['status']!='completed' or parent['domain']!='coherent':raise ValueError('Completed coherent-domain experiment required.')
    args.output.mkdir(parents=True,exist_ok=False)
    manifest=dict(status='running',input_sha256={},code_sha256={'scripts/audit_joint_canvas_depth.py':sha(Path(__file__))},
        reserved_roles=list(RESERVED),new_inference=False,applied_to_production=False,
        limitation='Secondary audit of shared visible pixels. Known mesh/cameras only; coverage changes and concavities require joint silhouette review. No anatomical semantic certification.')
    summary={};controls=json.loads((args.controls/'summary.json').read_text(encoding='utf-8'))
    for case in controls:
        record=controls[case];target_path=args.controls/case/'source.glb';target=trimesh.load(target_path,force='mesh',process=False)
        cameras={r:np.asarray(c['matrix']) for r,c in record['cameras'].items()};extent=float(target.extents.max());positions={}
        meshes=dict(target=target,**{key:trimesh.load(args.experiment/case/f'{key}-aligned.glb',force='mesh',process=False) for key in ('native','joint_canvas')})
        for path in [target_path,args.controls/case/'report.json',args.experiment/case/'report.json',*[args.experiment/case/f'{key}-aligned.glb' for key in ('native','joint_canvas')]]:manifest['input_sha256'][str(path)]=sha(path)
        if sha(target_path)!=record['source_asset_sha256']:raise ValueError('Known target drift.')
        for key,mesh in meshes.items():
            renderer=SurfaceRenderer(mesh,clay=True);positions[key]={}
            try:
                for role in ROLES:positions[key][role]=renderer.render(cameras[role],512,positions=True)
            finally:renderer.close()
        metrics={}
        for role in ROLES:
            a=positions['target'][role];mask=binary_erosion((a[:,:,3]>.5)&(positions['native'][role][:,:,3]>.5)&(positions['joint_canvas'][role][:,:,3]>.5),iterations=2)
            entry=dict(shared_pixels=int(mask.sum()),target_pixels=int((a[:,:,3]>.5).sum()),valid=bool(mask.sum()>=40))
            for key in ('native','joint_canvas'):
                distance=np.linalg.norm(positions[key][role][mask,:3]-a[mask,:3],axis=1)/extent
                entry[key]=dict(mean_relative=float(distance.mean()),p95_relative=float(np.percentile(distance,95))) if entry['valid'] else None
            metrics[role]=entry
        complete=all(metrics[r]['valid'] for r in ROLES)
        means={key:float(np.mean([metrics[r][key]['mean_relative'] for r in RESERVED])) for key in ('native','joint_canvas')} if complete else {}
        summary[case]=dict(metrics=metrics,reserved_means=means,all_views_valid=complete,
            mean_depth_improved=bool(complete and means['joint_canvas']<means['native']),global_promotion=False)
        print(case,means,flush=True)
    manifest.update(status='completed',source_unchanged=all(sha(ROOT/p)==d for p,d in manifest['input_sha256'].items()))
    save(args.output/'manifest.json',manifest);save(args.output/'summary.json',summary)


if __name__=='__main__':run_exclusive(main)
