"""Single frontal head priors, independent of inconsistent lateral feature correspondences."""
import argparse,json,os,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
os.environ['HF_HUB_OFFLINE']='1'
import numpy as np,trimesh
from PIL import Image
from app.front_head_control import supported_upper_region
from app.region_bundle import load_bundle_case,component_presence,screen_component_support
from app.reconstruction_engines import prepare_single_reference,reconstruct_master,MasterConfig
from app.master_benchmark import outward_copy,frame_master,fit_front_frame,compare_geometry
from app.texturing import SurfaceRenderer
from app.stage_quality import silhouette_metrics
from app.generation_lock import run_exclusive
from scripts.benchmark_stage_quality import CASES,ROLES,board,rgba_image
from scripts.experiment_projective_bands import sha,save


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=False)
    annotation_path=ROOT/'docs/annotations/head-landmarks-v1.json';annotations=json.loads(annotation_path.read_text(encoding='utf-8'))
    manifest=dict(status='running',input_sha256={str(annotation_path):sha(annotation_path)},code_sha256={p:sha(ROOT/p) for p in ('app/front_head_control.py','app/reconstruction_engines.py','app/master_benchmark.py','scripts/experiment_front_head_priors.py')},
        engines=['triposr-single','hunyuan-mini-single'],conditioning_roles=['front'],placement_roles=['front'],
        resolution=256,seed=12345,fixed_yaw=0,new_inferences_expected=6,known_development_cases=True,applied_to_production=False,
        criteria=dict(minimum_gain=.1,minimum_pixels=.2,maximum_iou_loss=.005,maximum_contour_regression=.05,minimum_component_support=.9),
        limitation='Compositional pilot: high-resolution frontal ROI plus a single-image prior versus existing multiview whole-object head. Not an isolated architecture comparison or automatic anatomical feature detector. No body assembly or painting.')
    save(args.output/'manifest.json',manifest);summary={}
    for case,ident in CASES.items():
        out=args.output/case;out.mkdir();folder=ROOT/'data/models'/ident
        source_path=ROOT/'data/experiments/stage-quality-v4'/case/'report.json';source=json.loads(source_path.read_text(encoding='utf-8'))
        for path,digest in source['input_sha256'].items():
            if sha(ROOT/path)!=digest:raise ValueError('Original source drift.')
        manifest['input_sha256'].update(source['input_sha256']);manifest['input_sha256'][str(source_path)]=sha(source_path)
        report=dict(source=ident,variants={},applied_to_final_model=False,painting_changed=False)
        if not annotations['cases'][case]['face_present']:
            report.update(reason='Explicit non-face control; no head crop or neural inference.',new_inference_executed=False,source_unchanged=True)
            summary[case]=report;save(out/'report.json',report);continue
        masks,bundle=load_bundle_case(ROOT/'data/experiments/head-bundles-v1',case,ident,ROOT)
        if 'front' not in masks:raise ValueError('Accepted frontal head bundle required.')
        for role in masks:
            path=ROOT/'data/experiments/head-bundles-v1'/case/'masks'/f'{role}.png';manifest['input_sha256'][str(path)]=sha(path)
        bundle_report=ROOT/'data/experiments/head-bundles-v1'/case/'report.json';manifest['input_sha256'][str(bundle_report)]=sha(bundle_report)
        extraction_path=ROOT/'data/experiments/regional-bundle-v3'/case/'report.json';extraction=json.loads(extraction_path.read_text(encoding='utf-8'));manifest['input_sha256'][str(extraction_path)]=sha(extraction_path)
        matrices={r:np.asarray(m) for r,m in source['fixed_matrices'].items()};refs={r:Image.open(folder/'references'/f'{r}.png').convert('RGBA') for r in ROLES}
        master=trimesh.load(folder/'model-high.glb',force='mesh',process=False)
        head,region=supported_upper_region(master,extraction['baseline_extraction']['plane_y'],matrices,masks)
        report['region']=region;target=head.bounds;extent=float(head.extents.max());center=head.bounds.mean(0)
        raw=refs['front'].copy();raw.putalpha(Image.fromarray(np.minimum(np.asarray(raw)[:,:,3],masks['front']).astype('uint8')))
        prepared=prepare_single_reference(raw);prepared.save(out/'conditioning.png');report['conditioning_sha256']=sha(out/'conditioning.png')
        control,_,front_fit=fit_front_frame(head,matrices['front'],masks['front'],center,extent)
        meshes={'base_fixed':head,'base_front_fit':control};stats={'base_fixed':{},'base_front_fit':dict(front_fit=front_fit)};images={}
        for engine in manifest['engines']:
            print(case,engine,'HEAD INFERENCE',flush=True)
            try:
                native,engine_stats=reconstruct_master({'front':prepared},MasterConfig(engine),notify=lambda msg:print(case,engine,msg,flush=True))
                native.export(out/f'{engine}-native.glb');oriented,winding=outward_copy(native);framed,_=frame_master(oriented,target,0)
                fitted,_,fit=fit_front_frame(framed,matrices['front'],masks['front'],center,extent)
                meshes[engine]=fitted;stats[engine]=dict(engine=engine_stats,winding=winding,front_fit=fit,native_sha256=sha(out/f'{engine}-native.glb'))
            except (ValueError,RuntimeError) as error:
                report['variants'][engine]=dict(status='failed',reason=str(error),accepted=False)
                save(out/'report.json',report)
        roles=[r for r in ROLES if r in masks];reserved=[r for r in roles if r!='front']
        for key,mesh in meshes.items():
            mesh.export(out/f'{key}-aligned.glb');renderer=SurfaceRenderer(mesh,clay=True);metrics={};images[key]={};presence=[]
            try:
                for role in roles:
                    rgba=renderer.render(matrices[role],512);metrics[role]=silhouette_metrics(masks[role]>128,rgba[:,:,3]>.5);images[key][role]=rgba_image(rgba)
                    if role.startswith(('front_','back_')):presence.append(component_presence(rgba[:,:,3]>.5,bundle['views'][role].get('component_segmentation',[])))
            finally:renderer.close()
            report['variants'][key]=dict(status='completed',stats=stats[key],metrics=metrics,component_support=screen_component_support(presence),triangles=len(mesh.faces),closed=bool(mesh.is_watertight))
        baseline=report['variants']['base_front_fit']['metrics']
        for engine in manifest['engines']:
            item=report['variants'].get(engine,{})
            if item.get('status')!='completed':continue
            decision=compare_geometry(baseline,item['metrics'],reserved)
            front_ok=item['metrics']['front']['iou']>=baseline['front']['iou']-.005 and item['metrics']['front']['contour_pixels']<=baseline['front']['contour_pixels']*1.05
            gain=decision.get('absolute_gain_pixels',0);before=decision['before'].get('mean_contour_pixels',0) or 0
            decision.update(front_preserved=bool(front_ok),accepted=bool(decision['accepted'] and gain>=max(.2,before*.1) and front_ok and item['component_support']['accepted'] and item['closed']),global_promotion=False)
            item['decision']=decision;print(case,engine,'HEAD RESULT',decision,flush=True)
        columns=[('reference','Referencia'),('base_front_fit','Cabeca atual: frente alinhada')]+[(engine,engine) for engine in manifest['engines'] if engine in images]
        board(out/'comparison.jpg',columns,('front','front_left','front_right'),images,refs,masks)
        report.update(source_unchanged=all(sha(ROOT/p)==d for p,d in source['input_sha256'].items()),reserved_roles=reserved)
        summary[case]=report;save(out/'report.json',report);save(args.output/'summary.json',summary)
    save(args.output/'summary.json',summary);manifest.update(status='completed',source_unchanged=all(sha(ROOT/p)==d for p,d in manifest['input_sha256'].items()));save(args.output/'manifest.json',manifest)


if __name__=='__main__':run_exclusive(main)
