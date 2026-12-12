"""Separate shared 3D head placement from shape using cached dense surfaces."""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np,trimesh
from PIL import Image
from app.head_placement import fit_head_placement
from app.master_benchmark import compare_geometry
from app.region_bundle import load_bundle_case,component_presence,screen_component_support
from app.texturing import SurfaceRenderer
from app.stage_quality import silhouette_metrics
from scripts.benchmark_stage_quality import CASES,ROLES,RESERVED,board,rgba_image
from scripts.experiment_projective_bands import sha,save


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--axes',type=Path,required=True);parser.add_argument('--color',type=Path,required=True);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=False)
    manifest=dict(status='running',new_inferences=0,painting_changed=False,applied_to_production=False,input_sha256={},code_sha256={p:sha(ROOT/p) for p in ('app/head_placement.py','scripts/experiment_head_placement.py','app/texturing.py')},
        training_roles=['front','left','back','right'],reserved_roles=list(RESERVED),same_yaw_per_engine=True,translation_fraction=.25,scale_bounds=[.6,1.4],maximum_evaluations=800,
        limitation='Known development cases, fixed baseline cameras and accepted mask hypotheses. Similarity placement only; no nonrigid deformation, new inference, body assembly or topology repair. All engines including existing head receive the same fit.')
    summary={};save(args.output/'manifest.json',manifest)
    for case,ident in CASES.items():
        if case=='chest':summary[case]=dict(reason='Explicit negative face control; no head fit.');continue
        out=args.output/case;out.mkdir();stage_path=ROOT/'data/experiments/stage-quality-v4'/case/'report.json';stage=json.loads(stage_path.read_text())
        for path,digest in stage['input_sha256'].items():
            if sha(ROOT/path)!=digest:raise ValueError('Original source drift.')
        manifest['input_sha256'].update(stage['input_sha256']);manifest['input_sha256'][str(stage_path)]=sha(stage_path)
        matrices={r:np.array(m) for r,m in stage['fixed_matrices'].items()};masks,bundle=load_bundle_case(ROOT/'data/experiments/head-bundles-v1',case,ident,ROOT);roles=[r for r in ROLES if r in masks];reserved=[r for r in roles if r in RESERVED]
        for role in masks:
            path=ROOT/'data/experiments/head-bundles-v1'/case/'masks'/f'{role}.png';manifest['input_sha256'][str(path)]=sha(path)
        refs={r:Image.open(ROOT/'data/models'/ident/'references'/f'{r}.png').convert('RGBA') for r in ROLES};paths=dict(base=args.axes/case/'base_front_fit-aligned.glb',triposr=args.color/case/'learned.glb',mini=args.axes/case/'hunyuan-mini-single-aligned.glb');meshes={};stats={};report=dict(variants={},reserved_roles=reserved)
        for engine,path in paths.items():
            manifest['input_sha256'][str(path)]=sha(path);before=trimesh.load(path,force='mesh',process=False);after,fit=fit_head_placement(before,matrices,masks)
            meshes[engine+'_front']=before;meshes[engine+'_shared']=after;stats[engine+'_shared']=fit
        images={}
        for key,mesh in meshes.items():
            mesh.export(out/f'{key}.glb');renderer=SurfaceRenderer(mesh,clay=True);metrics={};images[key]={};presence=[]
            try:
                for role in roles:
                    rgba=renderer.render(matrices[role],512);metrics[role]=silhouette_metrics(masks[role]>128,rgba[:,:,3]>.5);images[key][role]=rgba_image(rgba)
                    if role in RESERVED:presence.append(component_presence(rgba[:,:,3]>.5,bundle['views'][role].get('component_segmentation',[])))
            finally:renderer.close()
            report['variants'][key]=dict(metrics=metrics,fit=stats.get(key),component_support=screen_component_support(presence),closed=bool(mesh.is_watertight),triangles=len(mesh.faces))
        baseline=report['variants']['base_shared']['metrics']
        for engine in paths:
            item=report['variants'][engine+'_shared'];item['placement_only']=compare_geometry(report['variants'][engine+'_front']['metrics'],item['metrics'],reserved)
            decision=compare_geometry(baseline,item['metrics'],reserved);before=decision['before']['mean_contour_pixels'];cardinals=[r for r in roles if r not in RESERVED]
            training_stable=all(item['metrics'][r]['iou']>=baseline[r]['iou']-.005 and item['metrics'][r]['contour_pixels']<=baseline[r]['contour_pixels']*1.05 for r in cardinals)
            decision.update(all_training_views_stable=training_stable,accepted=bool(engine!='base' and decision['accepted'] and decision['absolute_gain_pixels']>=max(.2,before*.1) and training_stable and item['component_support']['accepted'] and item['closed']))
            item['versus_refitted_control']=decision;print(case,engine,'PLACEMENT',item['placement_only']['before']['mean_contour_pixels'],item['placement_only']['after']['mean_contour_pixels'],'CANDIDATE',decision['accepted'],flush=True)
        board(out/'comparison.jpg',[('reference','Referencia'),('base_shared','Controle: posicao livre'),('mini_front','Mini: encaixe frontal'),('mini_shared','Mini: posicao livre')],('front','front_left','front_right'),images,refs,masks)
        board(out/'triposr.jpg',[('reference','Referencia'),('base_shared','Controle: posicao livre'),('triposr_front','TripoSR: encaixe frontal'),('triposr_shared','TripoSR: posicao livre')],('front','front_left','front_right'),images,refs,masks)
        save(out/'report.json',report);summary[case]=report;save(args.output/'summary.json',summary)
    manifest.update(status='completed',source_unchanged=all(sha(ROOT/p)==d for p,d in manifest['input_sha256'].items()));save(args.output/'manifest.json',manifest)


if __name__=='__main__':main()
