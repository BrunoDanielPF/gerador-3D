"""Compare a frozen TripoSG protocol against existing dense masters in four classes."""
import argparse,json,sys,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np,trimesh
from PIL import Image
from app.triposg_control import reconstruct_triposg,WEIGHTS_REVISION,VENDOR_REVISION
from app.reconstruction_engines import prepare_single_reference
from app.master_benchmark import outward_copy,frame_master,compare_geometry
from app.head_placement import fit_head_placement
from app.region_bundle import load_bundle_case
from app.texturing import SurfaceRenderer
from app.stage_quality import silhouette_metrics
from app.generation_lock import run_exclusive
from scripts.benchmark_stage_quality import CASES,ROLES,RESERVED,board,rgba_image
from scripts.experiment_projective_bands import sha,save


def stream_sha(path):
    with Path(path).open('rb') as file:return hashlib.file_digest(file,'sha256').hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=False)
    prefetch_path=ROOT/'data/experiments/triposg-prefetch-v1/report.json';prefetch=json.loads(prefetch_path.read_text())
    if prefetch['status']!='completed' or prefetch['revision']!=WEIGHTS_REVISION or prefetch['vendor_revision']!=VENDOR_REVISION:raise ValueError('Pinned completed checkpoint required.')
    for path,digest in prefetch['file_sha256'].items():
        if stream_sha(Path(prefetch['cache_path'])/path)!=digest:raise ValueError('Weight drift.')
    manifest=dict(status='running',input_sha256={str(prefetch_path):sha(prefetch_path)},code_sha256={p:sha(ROOT/p) for p in ('app/triposg_control.py','app/head_placement.py','app/master_benchmark.py','scripts/benchmark_triposg.py','app/reconstruction_engines.py')},weights_revision=WEIGHTS_REVISION,vendor_revision=VENDOR_REVISION,
        new_inferences_expected=4,conditioning_roles=['front'],placement_roles=['front','left','back','right'],reserved_roles=list(RESERVED),fixed_yaw=0,fixed_up='Y',
        axis_rationale='Pilot fisher front/left/back/right renders confirmed native Y-up and front +Z. Fixed before inference/evaluation of the other three cases; no orientation selected using reserved images.',
        steps=50,resolution=256,tokens=2048,seed=12345,guidance=7.,component_offload=True,autocast_fp16=True,query_chunk=4096,known_development_cases=True,applied_to_production=False,
        criteria=dict(minimum_gain_fraction=.1,minimum_gain_pixels=.2,maximum_per_view_iou_loss=.005,maximum_per_view_contour_regression=.05,global_minimum_improved_cases=3),
        limitations=['Practical engine comparison: current masters used four conditioning images; TripoSG sees front only. Cardinal masks fit placement equally for both surfaces.','Existing per-view cameras were prepared against original outputs; not independent camera truth.','No validated semantic anatomy detector, automatic texture approval or proof of generalization.','Fisher pilot validated compatibility and orientation only; this benchmark reruns all four with identical precision context.'])
    save(args.output/'manifest.json',manifest);summary={}
    for case,ident in CASES.items():
        out=args.output/case;out.mkdir();folder=ROOT/'data/models'/ident;stage_path=ROOT/'data/experiments/stage-quality-v4'/case/'report.json';stage=json.loads(stage_path.read_text())
        for path,digest in stage['input_sha256'].items():
            if sha(ROOT/path)!=digest:raise ValueError('Original source drift.')
        manifest['input_sha256'].update(stage['input_sha256']);manifest['input_sha256'][str(stage_path)]=sha(stage_path)
        refs={r:Image.open(folder/'references'/f'{r}.png').convert('RGBA') for r in ROLES};matrices={r:np.array(m) for r,m in stage['fixed_matrices'].items()};prepared=prepare_single_reference(refs['front']);prepared.save(out/'conditioning.png')
        record=dict(status='running',variants={},conditioning_sha256=sha(out/'conditioning.png'),source=ident);save(out/'report.json',record)
        print(case,'TRIPOSG INFERENCE',flush=True)
        try:native,stats=reconstruct_triposg(prepared,notify=lambda s:print(case,s,flush=True),latent_path=out/'latents.npz')
        except Exception as error:
            record.update(status='failed',reason=f'{type(error).__name__}: {error}',accepted=False);summary[case]=record;save(out/'report.json',record);save(args.output/'summary.json',summary);continue
        native.export(out/'native.glb');record.update(native_sha256=sha(out/'native.glb'),stats=stats)
        baseline=trimesh.load(folder/'model-high.glb',force='mesh',process=False);oriented,winding=outward_copy(native);framed,initial=frame_master(oriented,baseline.bounds,0);record['winding']=winding
        masks={r:np.array(refs[r].getchannel('A')) for r in ROLES};base_fitted,base_fit=fit_head_placement(baseline,matrices,masks);candidate,candidate_fit=fit_head_placement(framed,matrices,masks)
        record['placements']=dict(baseline=base_fit,candidate=candidate_fit,candidate_native_to_aligned=(np.array(candidate_fit['matrix'])@initial).tolist())
        head_masks={}
        if case!='chest':
            head_masks,_=load_bundle_case(ROOT/'data/experiments/head-bundles-v1',case,ident,ROOT)
            for role in head_masks:
                path=ROOT/'data/experiments/head-bundles-v1'/case/'masks'/f'{role}.png';manifest['input_sha256'][str(path)]=sha(path)
        meshes=dict(baseline_fixed=baseline,baseline_shared=base_fitted,triposg=candidate);images={}
        for key,mesh in meshes.items():
            mesh.export(out/f'{key}.glb');renderer=SurfaceRenderer(mesh,clay=True);metrics={};images[key]={}
            try:
                for role in ROLES:
                    rgba=renderer.render(matrices[role],512);entry=silhouette_metrics(masks[role]>128,rgba[:,:,3]>.5);images[key][role]=rgba_image(rgba)
                    if role in head_masks:
                        yy,xx=np.nonzero(head_masks[role]>128);ys=slice(max(0,yy.min()-10),min(512,yy.max()+11));xs=slice(max(0,xx.min()-10),min(512,xx.max()+11));entry['head_window']=silhouette_metrics(masks[role][ys,xs]>128,rgba[ys,xs,3]>.5)
                    metrics[role]=entry
            finally:renderer.close()
            record['variants'][key]=dict(metrics=metrics,triangles=len(mesh.faces),closed=bool(mesh.is_watertight))
        a=record['variants']['baseline_shared']['metrics'];b=record['variants']['triposg']['metrics'];decision=compare_geometry(a,b,RESERVED);before=decision['before']['mean_contour_pixels'];all_stable=all(b[r]['iou']>=a[r]['iou']-.005 and b[r]['contour_pixels']<=a[r]['contour_pixels']*1.05 for r in ROLES)
        head_stable=all(b[r]['head_window']['valid'] and b[r]['head_window']['iou']>=a[r]['head_window']['iou']-.005 and b[r]['head_window']['contour_pixels']<=a[r]['head_window']['contour_pixels']*1.05 for r in ROLES if 'head_window' in a[r])
        decision.update(all_eight_views_stable=all_stable,head_window_stable=head_stable,accepted=bool(decision['accepted'] and decision['absolute_gain_pixels']>=max(.2,before*.1) and all_stable and head_stable and candidate.is_watertight),global_promotion=False)
        record.update(status='completed',decision=decision);summary[case]=record;save(out/'report.json',record);save(args.output/'summary.json',summary)
        board(out/'comparison.jpg',[('reference','Referencia'),('baseline_fixed','Mestre atual'),('baseline_shared','Atual: posicao comum'),('triposg','TripoSG: posicao comum')],('front','front_left','back_right'),images,refs)
        if head_masks:board(out/'head-comparison.jpg',[('reference','Referencia'),('baseline_shared','Atual: posicao comum'),('triposg','TripoSG: posicao comum')],('front','front_left','front_right'),images,refs,head_masks)
        print(case,'TRIPOSG RESULT',decision,flush=True)
    manifest.update(status='completed',source_unchanged=all(sha(ROOT/p)==d for p,d in manifest['input_sha256'].items()),completed_inferences=sum(r['status']=='completed' for r in summary.values()),global_numeric_candidate=sum(r.get('decision',{}).get('accepted',False) for r in summary.values())>=3)
    save(args.output/'manifest.json',manifest)


if __name__=='__main__':run_exclusive(main)
