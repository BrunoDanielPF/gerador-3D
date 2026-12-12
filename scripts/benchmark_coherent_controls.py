"""Reconstruct eight-view renders of known textured meshes; compare fixed obliques."""
import argparse,json,os,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
os.environ['HF_HUB_OFFLINE']='1'
import numpy as np,trimesh
from PIL import Image
from scipy.ndimage import binary_erosion
from app.coherent_control import known_cameras,reconstruct_control,fit_cardinal_frame,CARDINALS
from app.master_benchmark import outward_copy,metrics_summary,compare_geometry
from app.texturing import SurfaceRenderer
from app.stage_quality import silhouette_metrics
from app.epipolar_audit import audit_pair
from app.asset_attributes import load_paint_mesh
from app.generation_lock import run_exclusive
from scripts.benchmark_stage_quality import CASES,ROLES,board,rgba_image
from scripts.experiment_projective_bands import sha,save

RESERVED=tuple(r for r in ROLES if r not in CARDINALS)


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=False)
    manifest=dict(status='running',input_sha256={},code_sha256={p:sha(ROOT/p) for p in ('app/coherent_control.py','scripts/benchmark_coherent_controls.py','app/epipolar_audit.py','app/master_benchmark.py')},
        cases=list(CASES),conditioning_roles=list(CARDINALS),placement_roles=list(CARDINALS),reserved_roles=list(RESERVED),
        framings=['native','preserve_canvas'],new_neural_inferences=8,seed=12345,steps=8,resolution=256,
        known_development_cases=True,applied_to_production=False,polygon_reduction=False,texture_regenerated=False,
        limitation='Targets are renders of existing textured LOD0 meshes, including their defects. Tests inverse reconstruction, not fidelity to original drawings; source bounds provide scale/center.')
    save(args.output/'manifest.json',manifest);summary={}
    for case,ident in CASES.items():
        out=args.output/case;out.mkdir();reference_dir=out/'references';reference_dir.mkdir()
        source_path=ROOT/'data/models'/ident/'model.glb';manifest['input_sha256'][str(source_path)]=sha(source_path)
        target=load_paint_mesh(source_path);extent=float(target.extents.max());target.apply_translation(-target.bounds.mean(0));target.apply_scale(2/extent)
        target.export(out/'source.glb');cameras=known_cameras(target)
        refs={};positions={};renderer=SurfaceRenderer(target)
        try:
            for role in ROLES:
                refs[role]=rgba_image(renderer.render(cameras[role][1],512));refs[role].save(reference_dir/f'{role}.png')
                positions[role]=renderer.render(cameras[role][1],512,positions=True)
        finally:renderer.close()
        source_samples=target.vertices[np.linspace(0,len(target.vertices)-1,30,dtype=int)]
        consistency=[]
        from app.head_projection import project_pixels
        for role in ('left','right'):
            for point in source_samples:
                a=project_pixels([point],cameras['front'][1])[0];b=project_pixels([point],cameras[role][1])[0]
                if np.any(np.r_[a,b]<0) or np.any(np.r_[a,b]>511):continue
                consistency.append(audit_pair(cameras['front'][1],cameras['front'][0]['position'],cameras[role][1],a,b,0)['nominal_distance_pixels'])
        report=dict(source=ident,source_sha256=sha(source_path),target_triangles=len(target.faces),
            source_asset_sha256=sha(out/'source.glb'),cameras={r:dict(camera=c[0],matrix=c[1].tolist()) for r,c in cameras.items()},
            reference_sha256={r:sha(reference_dir/f'{r}.png') for r in ROLES},variants={},
            exact_correspondence_check=dict(pairs=len(consistency),maximum_epipolar_gap_pixels=max(consistency),semantic_landmarks=False))
        images={}
        for framing in ('native','preserve_canvas'):
            print(case,framing,'INFERENCE',flush=True)
            mesh,stats=reconstruct_control({r:refs[r] for r in CARDINALS},framing,notify=lambda message:print(case,framing,message,flush=True))
            native_path=out/f'{framing}-native.glb';mesh.export(native_path)
            oriented,winding=outward_copy(mesh);aligned,fit=fit_cardinal_frame(oriented,target,cameras,refs)
            aligned.export(out/f'{framing}-aligned.glb');metrics={};images[framing]={};renderer=SurfaceRenderer(aligned,clay=True)
            try:
                for role in ROLES:
                    rgba=renderer.render(cameras[role][1],512);p=renderer.render(cameras[role][1],512,positions=True)
                    entry=silhouette_metrics(np.asarray(refs[role])[:,:,3]>128,rgba[:,:,3]>.5)
                    overlap=binary_erosion((p[:,:,3]>.5)&(positions[role][:,:,3]>.5),iterations=2)
                    entry['surface_position']=dict(valid=bool(overlap.sum()>=40),overlap_pixels=int(overlap.sum()),
                        mean_distance_relative=float(np.linalg.norm(p[overlap,:3]-positions[role][overlap,:3],axis=1).mean()/2) if overlap.sum()>=40 else None)
                    metrics[role]=entry;images[framing][role]=rgba_image(rgba)
            finally:renderer.close()
            report['variants'][framing]=dict(stats=stats,winding=winding,placement=fit,metrics=metrics,
                training=metrics_summary(metrics,CARDINALS),reserved=metrics_summary(metrics,RESERVED),native_sha256=sha(native_path))
            save(out/'report.json',report)
            print(case,framing,'RESERVED',report['variants'][framing]['reserved'],flush=True)
        report['framing_comparison']=compare_geometry(report['variants']['native']['metrics'],report['variants']['preserve_canvas']['metrics'],RESERVED)
        report['source_unchanged']=sha(source_path)==report['source_sha256'];summary[case]=report
        save(out/'report.json',report);save(args.output/'summary.json',summary)
        board(out/'comparison.jpg',[('reference','Origem 3D renderizada'),('native','Reconstrucao: recorte'),('preserve_canvas','Reconstrucao: tela fixa')],('front','front_left','back_right'),images,refs)
    manifest.update(status='completed',source_unchanged=all(sha(ROOT/p)==d for p,d in manifest['input_sha256'].items()))
    save(args.output/'manifest.json',manifest)


if __name__=='__main__':run_exclusive(main)
