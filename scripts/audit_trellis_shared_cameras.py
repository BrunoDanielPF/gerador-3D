"""Pre-register and evaluate alternative masters with the same shared camera fitting budget."""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np,trimesh
from PIL import Image
from app.shared_orbit import fit_shared_orbit
from app.master_benchmark import outward_copy,compare_geometry
from app.stage_quality import silhouette_metrics
from app.texturing import SurfaceRenderer
from scripts.benchmark_stage_quality import CASES,ROLES,RESERVED,board,rgba_image
from scripts.experiment_projective_bands import sha,save


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--source',type=Path,required=True);parser.add_argument('--output',type=Path,required=True);parser.add_argument('--register-only',action='store_true');args=parser.parse_args()
    paths=('app/shared_orbit.py','app/master_benchmark.py','scripts/audit_trellis_shared_cameras.py')
    if args.register_only:
        args.output.mkdir(parents=True,exist_ok=False);protocol=dict(status='registered',code_sha256={p:sha(ROOT/p) for p in paths},cases=list(CASES),training_roles=['front','left','back','right'],reserved_roles=list(RESERVED),families=['perspective','parallel'],select_family_by='Lowest cardinal training loss, separately for each master; never reserved score.',fixed_yaw=0,maximum_evaluations_per_start=900,starts=2,applied_to_production=False,
            limitation='Secondary camera protocol frozen before observing Native benchmark scores. Baseline shared-orbit fits reused only with exact input and algorithm hashes. Masters are supplied; drawing cameras are unknown. No shape changes or texture evaluation.')
        save(args.output/'protocol.json',protocol);print('REGISTERED',sha(args.output/'protocol.json'));return
    protocol=json.loads((args.output/'protocol.json').read_text())
    for path,digest in protocol['code_sha256'].items():
        if sha(ROOT/path)!=digest:raise ValueError('Registered code drift.')
    source_manifest=json.loads((args.source/'manifest.json').read_text());baseline_root=ROOT/'data/experiments/shared-orbit-original-v1';baseline_manifest=json.loads((baseline_root/'manifest.json').read_text())
    if source_manifest['status']!='completed' or baseline_manifest['status']!='completed':raise ValueError('Completed benchmark and baseline required.')
    for path,digest in {**source_manifest['input_sha256'],**source_manifest['code_sha256'],**baseline_manifest['input_sha256'],**baseline_manifest['code_sha256']}.items():
        if sha(ROOT/path)!=digest:raise ValueError('Source or algorithm drift: '+path)
    runs=json.loads((args.source/'summary.json').read_text())
    manifest=dict(status='running',input_sha256={str(args.output/'protocol.json'):sha(args.output/'protocol.json'),str(args.source/'manifest.json'):sha(args.source/'manifest.json'),str(args.source/'summary.json'):sha(args.source/'summary.json'),str(baseline_root/'manifest.json'):sha(baseline_root/'manifest.json')},code_sha256=protocol['code_sha256'],new_inferences=0,applied_to_production=False);save(args.output/'manifest.json',manifest);summary={}
    for case,ident in CASES.items():
        native_dir=ROOT/runs[case]['folder'];original=json.loads((native_dir/'report.json').read_text());out=args.output/case;out.mkdir()
        if original['status']!='completed':summary[case]=dict(status='abstained',reason='Native engine failed.');save(args.output/'summary.json',summary);continue
        baseline_path=baseline_root/case/'drawing/report.json';baseline=json.loads(baseline_path.read_text());manifest['input_sha256'][str(baseline_path)]=sha(baseline_path)
        native=native_dir/'model.glb'
        if sha(native)!=original['output_sha256']['model.glb'] or sha(native_dir/'report.json')!=runs[case]['report_sha256']:raise ValueError('Native mesh drift.')
        manifest['input_sha256'][str(native)]=sha(native);mesh,winding=outward_copy(trimesh.load(native,force='mesh',process=False))
        unique,remap=np.unique(np.asarray(mesh.vertices,dtype='<f4'),axis=0,return_inverse=True);exact_weld_closed=bool(trimesh.Trimesh(unique,remap[mesh.faces],process=False).is_watertight)
        refs={r:Image.open(ROOT/'data/experiments/sheet-coordinates-v2'/case/f'{r}.png').convert('RGBA') for r in ROLES};variants={};images={}
        for family in protocol['families']:
            key='restored_'+family;print(case,family,'CALIBRATE NEW MASTER',flush=True);views,fit=fit_shared_orbit(mesh,refs,family);renderer=SurfaceRenderer(mesh,clay=True);metrics={};images[family]={}
            try:
                for role in ROLES:
                    rgba=renderer.render(views[role]['matrix'],512);metrics[role]=silhouette_metrics(np.array(refs[role])[:,:,3]>128,rgba[:,:,3]>.5);images[family][role]=rgba_image(rgba)
            finally:renderer.close()
            variants[family]=dict(fit=fit,metrics=metrics,versus_same_family=compare_geometry(baseline['variants'][key]['metrics'],metrics,RESERVED),cameras={r:dict(matrix=v['matrix'].tolist(),camera=v['camera']) for r,v in views.items()})
        base_family=min(protocol['families'],key=lambda f:baseline['variants']['restored_'+f]['fit']['training_loss']);new_family=min(variants,key=lambda f:variants[f]['fit']['training_loss']);base=baseline['variants']['restored_'+base_family];new=variants[new_family]
        decision=compare_geometry(base['metrics'],new['metrics'],RESERVED);before=decision['before']['mean_contour_pixels'];all_stable=all(new['metrics'][r]['iou']>=base['metrics'][r]['iou']-.005 and new['metrics'][r]['contour_pixels']<=base['metrics'][r]['contour_pixels']*1.05 for r in ROLES)
        geometry_gate=bool(decision['accepted'] and decision['absolute_gain_pixels']>=max(.2,before*.1) and all_stable)
        decision.update(all_eight_stable=all_stable,geometry_gate=geometry_gate,accepted=False,exact_position_weld_closed=exact_weld_closed,global_promotion=False,limitation='Camera/contour study only. UV-indexed closure is not a topology criterion. Exact-position welding is inspection only. No semantic anatomy or texture approval.')
        base_mesh=trimesh.load(ROOT/'data/models'/ident/'model-high.glb',force='mesh',process=False);renderer=SurfaceRenderer(base_mesh,clay=True);images['baseline']={}
        try:
            for role in ('front','front_left','back_right'):images['baseline'][role]=rgba_image(renderer.render(np.array(base['cameras'][role]['matrix']),512))
        finally:renderer.close()
        board(out/'comparison.jpg',[('reference','Referencia restaurada'),('baseline','Mestre: camera por treino'),('perspective','Native: perspectiva'),('parallel','Native: paralela')],('front','front_left','back_right'),images,refs)
        summary[case]=dict(status='completed',variants=variants,selected_baseline_family=base_family,selected_native_family=new_family,decision=decision,winding=winding,indexed_closed=bool(mesh.is_watertight),exact_position_weld_closed=exact_weld_closed);save(out/'report.json',summary[case]);save(args.output/'summary.json',summary);print(case,'SHARED RESULT',decision,flush=True)
    manifest.update(status='completed',source_unchanged=all(sha(ROOT/p)==d for p,d in manifest['input_sha256'].items()));save(args.output/'manifest.json',manifest)


if __name__=='__main__':main()

