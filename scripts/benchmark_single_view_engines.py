"""Two native single-view architectures, four objects, paired fragment ablation."""
import os
os.environ['HF_HUB_OFFLINE']='1'
import argparse,hashlib,json,sys,time,traceback,subprocess,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np,trimesh
from PIL import Image
from app.reconstruction_engines import MasterConfig,prepare_single_reference,reconstruct_master
from app.master_benchmark import frame_master,fit_front_frame,metrics_summary,compare_geometry,outward_copy
from app.geometry import clean_fragments
from app.texturing import SurfaceRenderer
from app.stage_quality import silhouette_metrics
from app.generation_lock import run_exclusive
from scripts.benchmark_stage_quality import CASES,ROLES,mesh_record,board,rgba_image


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def save(path,data):Path(path).write_text(json.dumps(data,indent=2,allow_nan=False),encoding='utf-8')


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True);parser.add_argument('--reuse-native',type=Path);args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=False)
    reused=None
    if args.reuse_native:
        old_manifest=json.loads((args.reuse_native/'manifest.json').read_text(encoding='utf-8'))
        if old_manifest['status']!='completed' or old_manifest['code_sha256']['app/reconstruction_engines.py']!=sha(ROOT/'app/reconstruction_engines.py') or old_manifest['code_sha256']['app/geometry.py']!=sha(ROOT/'app/geometry.py'):
            raise ValueError('Completed native run with unchanged inference adapters required.')
        reused=json.loads((args.reuse_native/'summary.json').read_text(encoding='utf-8'))
    manifest=dict(status='running',conditioning_roles=['front'],placement_roles=['front'],reserved_roles=[r for r in ROLES if r!='front'],native_yaw_candidates=[0,90,180,270],
        orientation_ambiguity_iou_margin=.01,seed=12345,resolution=256,offline=True,painted=False,polygon_reduction=False,
        placement_gauge='Two screen-plane translations and uniform scale; center depth fixed. No frontal depth/scale ambiguity.',
        fragment_ablation='Native output versus existing fragment filter; identical raw-trained transform, no cleanup refit.',
        known_development_cases=True,applied_to_production=False,input_sha256={},
        native_reused_from=str(args.reuse_native) if args.reuse_native else None,
        normal_orientation='Outward winding normalized on evaluation copies; native files retained unchanged.',
        code_sha256={p:sha(ROOT/p) for p in ('app/reconstruction_engines.py','app/master_benchmark.py','app/geometry.py','scripts/benchmark_single_view_engines.py','scripts/experiment_regional_head.py')},
        vendor_revisions={name:subprocess.check_output(['git','-C',str(ROOT/'vendor'/name),'rev-parse','HEAD'],text=True).strip() for name in ('TripoSR','Hunyuan3D-2')},
        criteria='5% and 0.2px reserved contour gain; no per-view IoU loss >0.005 or contour regression >5%; all seven reserved views valid. Numerical screen is not adoption.',
        limitations=['One image only for both engines; not directly ranked against four-view inference.','Native encoders/background processing differ.','Canonical yaw selected by frontal silhouette; near ties remain unconfirmed.','Frozen E00 cameras were previously prepared on these drawing sets; not an unseen dataset.'])
    summary={};save(args.output/'manifest.json',manifest)
    for case,ident in CASES.items():
        folder=ROOT/'data/models'/ident;out=args.output/case;out.mkdir();baseline_path=ROOT/'data/experiments/stage-quality-v4'/case/'report.json';baseline=json.loads(baseline_path.read_text(encoding='utf-8'))
        for path,digest in baseline['input_sha256'].items():
            if sha(ROOT/path)!=digest:raise ValueError('Frozen source changed.')
        manifest['input_sha256'].update(baseline['input_sha256']);manifest['input_sha256'][str(baseline_path.relative_to(ROOT))]=sha(baseline_path)
        reference=prepare_single_reference(Image.open(folder/'references/front.png'));reference.save(out/'conditioning-front.png')
        refs={r:Image.open(folder/'references'/f'{r}.png').convert('RGBA') for r in ROLES};masks={r:np.asarray(refs[r])[:,:,3] for r in ROLES};matrices={r:np.asarray(v) for r,v in baseline['fixed_matrices'].items()}
        bounds=np.asarray(mesh_record(trimesh.load(folder/'model-high.glb',force='mesh',process=False))['bounds']);center=bounds.mean(0);extent=float((bounds[1]-bounds[0]).max())
        result=dict(source=ident,conditioning_sha256=sha(out/'conditioning-front.png'),engines={},production_changed=False)
        all_images={}
        for engine in ('triposr-single','hunyuan-mini-single'):
            dest=out/engine;dest.mkdir();record=dict(status='running',conditioning_sha256=result['conditioning_sha256']);result['engines'][engine]=record
            try:
                if reused is None:
                    print(case,engine,'INFERENCE',flush=True);raw,stats=reconstruct_master({'front':reference},MasterConfig(engine),notify=lambda s:print(s,flush=True));raw.export(dest/'native.glb');record['new_inference_executed']=True
                else:
                    previous=reused[case]['engines'][engine];native=args.reuse_native/case/engine/'native.glb'
                    if previous['status']!='completed' or previous['conditioning_sha256']!=result['conditioning_sha256'] or sha(native)!=previous['native_sha256']:raise ValueError('Native inference cache mismatch.')
                    shutil.copyfile(native,dest/'native.glb');raw=trimesh.load(native,force='mesh',process=False);stats=previous['stats'];record.update(new_inference_executed=False,inference_reused_from=str(native),reused_native_sha256=sha(native))
                record.update(stats=stats,native=mesh_record(raw),native_sha256=sha(dest/'native.glb'))
                filtered=clean_fragments(raw);raw,normalization=outward_copy(raw);cleaned,clean_normalization=outward_copy(filtered)
                record.update(winding_normalization=normalization,cleaned_winding_normalization=clean_normalization)
                record['cleanup']=dict(raw_triangles=len(raw.faces),cleaned_triangles=len(cleaned.faces),removed_triangles=len(raw.faces)-len(cleaned.faces),threshold_faces=max(40,len(raw.faces)*.001),refitted=False)
                candidates=[]
                for yaw in manifest['native_yaw_candidates']:
                    framed,frame=frame_master(raw,bounds,yaw);fitted,placement,fit=fit_front_frame(framed,matrices['front'],masks['front'],center,extent)
                    renderer=SurfaceRenderer(fitted,clay=True)
                    try:alpha=renderer.render(matrices['front'],128)[:,:,3]>.5
                    finally:renderer.close()
                    target=np.asarray(refs['front'].resize((128,128),Image.Resampling.NEAREST))[:,:,3]>128;iou=float((alpha&target).sum()/max(1,(alpha|target).sum()))
                    candidates.append(dict(yaw=yaw,front_iou_proxy=iou,placement=fit,transform=(placement@frame).tolist()))
                ordered=sorted(candidates,key=lambda v:-v['front_iou_proxy']);chosen=ordered[0];margin=chosen['front_iou_proxy']-ordered[1]['front_iou_proxy'];record.update(orientation_candidates=candidates,chosen_yaw=chosen['yaw'],orientation_iou_margin=margin,orientation_unconfirmed=margin<.01,transform=chosen['transform'])
                record['metrics']={};all_images[engine]={}
                for name,mesh in [('native',raw),('cleaned',cleaned)]:
                    aligned=mesh.copy();aligned.apply_transform(np.asarray(chosen['transform']));aligned.export(dest/f'{name}-aligned.glb');record['metrics'][name]={};images={};renderer=SurfaceRenderer(aligned,clay=True)
                    try:
                        for role in ROLES:
                            rgba=renderer.render(matrices[role],512);record['metrics'][name][role]=silhouette_metrics(masks[role]>128,rgba[:,:,3]>.5);images[role]=rgba_image(rgba)
                    finally:renderer.close()
                    all_images[engine][name]=images
                reserved=manifest['reserved_roles'];record['raw_reserved']=metrics_summary(record['metrics']['native'],reserved);record['cleanup_screen']=compare_geometry(record['metrics']['native'],record['metrics']['cleaned'],reserved)
                record['status']='completed';print(case,engine,'RESULT',record['raw_reserved'],'removed',record['cleanup']['removed_triangles'],'yaw_unconfirmed',record['orientation_unconfirmed'],flush=True)
                board(dest/'cleanup.jpg',[('reference','Referencia'),('native','Saida nativa'),('cleaned','Mesma pose: limpeza')],('front','front_left','back_right'),all_images[engine],refs)
            except Exception as error:
                record.update(status='failed',error=type(error).__name__+': '+str(error),traceback=traceback.format_exc(),quality_conclusion=None);print(case,engine,'UNAVAILABLE',record['error'],flush=True)
            save(dest/'report.json',record);save(out/'report.json',result);summary[case]=result;save(args.output/'summary.json',summary);save(args.output/'manifest.json',manifest)
        a=result['engines']['triposr-single'];b=result['engines']['hunyuan-mini-single']
        if a['status']==b['status']=='completed':
            comparison=compare_geometry(a['metrics']['native'],b['metrics']['native'],manifest['reserved_roles']);comparison['orientation_margin_passed']=not(a['orientation_unconfirmed'] or b['orientation_unconfirmed']);comparison['semantic_orientation_confirmed']=False
            fa=a['metrics']['native']['front'];fb=b['metrics']['native']['front'];comparison['observed_front_preserved']=bool(fb['valid'] and fa['valid'] and fb['iou']>=fa['iou']-.005 and fb['contour_pixels']<=fa['contour_pixels']*1.05)
            comparison['candidate_for_further_seeds']=bool(comparison['accepted'] and comparison['orientation_margin_passed'] and comparison['observed_front_preserved']);result['architecture_comparison']=comparison
            images={engine:views['native'] for engine,views in all_images.items()};board(out/'comparison.jpg',[('reference','Referencia'),('triposr-single','TripoSR: uma vista'),('hunyuan-mini-single','Hunyuan mini: uma vista')],('front','front_left','back_right'),images,refs)
        result['source_unchanged']=all(sha(ROOT/path)==digest for path,digest in baseline['input_sha256'].items());summary[case]=result;save(out/'report.json',result);save(args.output/'summary.json',summary)
    manifest.update(status='completed',source_unchanged=all(sha(ROOT/path)==digest for path,digest in manifest['input_sha256'].items()));save(args.output/'manifest.json',manifest)


if __name__=='__main__':run_exclusive(main)
