"""Re-evaluate cached frontal head priors with one fixed yaw per engine."""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np,trimesh
from PIL import Image
from app.master_benchmark import outward_copy,frame_master,fit_front_frame,compare_geometry
from app.region_bundle import load_bundle_case,component_presence,screen_component_support
from app.texturing import SurfaceRenderer
from app.stage_quality import silhouette_metrics
from scripts.benchmark_stage_quality import CASES,ROLES,board,rgba_image
from scripts.experiment_projective_bands import sha,save


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--source',type=Path,required=True);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=False)
    source_manifest=json.loads((args.source/'manifest.json').read_text())
    if source_manifest['status']!='completed':raise ValueError('Completed cache required.')
    for path,digest in source_manifest['input_sha256'].items():
        if sha(ROOT/path)!=digest:raise ValueError('Input drift: '+path)
    yaws={'triposr-single':270,'hunyuan-mini-single':0}
    manifest=dict(status='running',fixed_engine_yaws=yaws,new_geometry_inferences=0,applied_to_production=False,
        source_manifest_sha256=sha(args.source/'manifest.json'),code_sha256={p:sha(ROOT/p) for p in ('scripts/audit_head_prior_axes.py','app/master_benchmark.py')},
        rationale='TripoSR adapter normalized only up, not frontal axis. Fixed yaw 270 was used for all four earlier whole-object single-view controls; Mini used zero. No yaw selected using reserved views.',
        limitation='Axis correction does not calibrate reference cameras or confirm anatomy. Original zero-yaw TripoSR comparison is superseded for shape assessment.')
    summary={};save(args.output/'manifest.json',manifest)
    for case,ident in CASES.items():
        old=json.loads((args.source/case/'report.json').read_text());out=args.output/case;out.mkdir()
        if not old.get('reserved_roles'):
            summary[case]=dict(reason=old['reason'],new_geometry_inferences=0);continue
        stage=json.loads((ROOT/'data/experiments/stage-quality-v4'/case/'report.json').read_text());matrices={r:np.array(m) for r,m in stage['fixed_matrices'].items()}
        masks,bundle=load_bundle_case(ROOT/'data/experiments/head-bundles-v1',case,ident,ROOT);roles=[r for r in ROLES if r in masks]
        refs={r:Image.open(ROOT/'data/models'/ident/'references'/f'{r}.png').convert('RGBA') for r in ROLES}
        original=trimesh.load(args.source/case/'base_fixed-aligned.glb',force='mesh',process=False);target=original.bounds;center=target.mean(0);extent=float(original.extents.max())
        meshes={'base_front_fit':trimesh.load(args.source/case/'base_front_fit-aligned.glb',force='mesh',process=False)};stats={};inputs={};report=dict(variants={},reserved_roles=old['reserved_roles'],painting_changed=False,body_assembly=False)
        for engine,yaw in yaws.items():
            path=args.source/case/f'{engine}-native.glb'
            if sha(path)!=old['variants'][engine]['stats']['native_sha256']:raise ValueError('Cached native mesh drift.')
            inputs[str(path)]=sha(path);native=trimesh.load(path,force='mesh',process=False);oriented,winding=outward_copy(native);framed,frame=frame_master(oriented,target,yaw)
            fitted,fit_transform,fit=fit_front_frame(framed,matrices['front'],masks['front'],center,extent);meshes[engine]=fitted
            stats[engine]=dict(fixed_yaw=yaw,winding=winding,front_fit=fit,native_to_aligned=(fit_transform@frame).tolist(),native_sha256=sha(path))
        images={}
        for key,mesh in meshes.items():
            mesh.export(out/f'{key}-aligned.glb');images[key]={};metrics={};presence=[];renderer=SurfaceRenderer(mesh,clay=True)
            try:
                for role in roles:
                    rgba=renderer.render(matrices[role],512);metrics[role]=silhouette_metrics(masks[role]>128,rgba[:,:,3]>.5);images[key][role]=rgba_image(rgba)
                    if role.startswith(('front_','back_')):presence.append(component_presence(rgba[:,:,3]>.5,bundle['views'][role].get('component_segmentation',[])))
            finally:renderer.close()
            report['variants'][key]=dict(metrics=metrics,stats=stats.get(key,{}),component_support=screen_component_support(presence),closed=bool(mesh.is_watertight),triangles=len(mesh.faces))
        baseline=report['variants']['base_front_fit']['metrics']
        for engine in yaws:
            item=report['variants'][engine];decision=compare_geometry(baseline,item['metrics'],report['reserved_roles']);before=decision['before']['mean_contour_pixels']
            front_ok=item['metrics']['front']['iou']>=baseline['front']['iou']-.005 and item['metrics']['front']['contour_pixels']<=baseline['front']['contour_pixels']*1.05
            decision.update(front_preserved=bool(front_ok),accepted=bool(decision['accepted'] and decision['absolute_gain_pixels']>=max(.2,before*.1) and front_ok and item['component_support']['accepted'] and item['closed']))
            item['decision']=decision;print(case,engine,json.dumps(decision),flush=True)
        report['input_sha256']=inputs;board(out/'comparison.jpg',[('reference','Referencia'),('base_front_fit','Mestre atual: cabeca'),('triposr-single','TripoSR: eixo corrigido'),('hunyuan-mini-single','Hunyuan Mini: cabeca')],('front','front_left','front_right'),images,refs,masks)
        save(out/'report.json',report);summary[case]=report;save(args.output/'summary.json',summary)
    manifest['status']='completed';save(args.output/'manifest.json',manifest)


if __name__=='__main__':main()
