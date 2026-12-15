"""Measure native geometry/appearance candidates with frozen previous cameras."""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np,trimesh
from PIL import Image
from scipy.ndimage import binary_erosion
from app.asset_attributes import load_paint_mesh
from app.master_benchmark import frame_master,outward_copy,compare_geometry
from app.head_placement import fit_head_placement
from app.texturing import SurfaceRenderer
from app.stage_quality import silhouette_metrics,appearance_metrics
from scripts.benchmark_stage_quality import CASES,ROLES,RESERVED,board,rgba_image
from scripts.experiment_projective_bands import sha,save


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--experiment',type=Path,required=True);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=False)
    manifest=json.loads((args.experiment/'manifest.json').read_text());runs=json.loads((args.experiment/'summary.json').read_text())
    if manifest['status']!='completed':raise ValueError('Completed four-class inference required.')
    evidence=dict(status='running',input_sha256={str(args.experiment/p):sha(args.experiment/p) for p in ('manifest.json','summary.json')},code_sha256={p:sha(ROOT/p) for p in ('scripts/evaluate_trellis_native_cases.py','app/master_benchmark.py','app/head_placement.py','app/texturing.py','app/stage_quality.py')},criteria=manifest['criteria'],fixed_yaw=0,fixed_up='Y',conditioning_roles=['front'],placement_roles=['front','left','back','right'],reserved_roles=list(RESERVED),new_inferences=0,applied_to_production=False,limitation='Previous fixed per-view cameras favor the original master. Equal cardinal similarity fit budgets; cached baseline verified. Color on shared image overlap compares combined shape/registration/appearance, not a texture-only loss. Comparison does not certify semantic anatomy or novel-input generalization.')
    save(args.output/'manifest.json',evidence);summary={}
    for case,ident in CASES.items():
        print(case,'EVALUATING',flush=True);out=args.output/case;out.mkdir();native_dir=ROOT/runs[case]['folder'];report_path=native_dir/'report.json';run=json.loads(report_path.read_text());base_dir=ROOT/'data/experiments/triposg-benchmark-v1'/case;base_record=json.loads((base_dir/'report.json').read_text());stage_path=ROOT/'data/experiments/stage-quality-v4'/case/'report.json';stage=json.loads(stage_path.read_text());folder=ROOT/'data/models'/ident
        if sha(report_path)!=runs[case]['report_sha256'] or sha(native_dir/'model.glb')!=run['output_sha256']['model.glb']:raise ValueError('Native drift.')
        for path,digest in {**stage['input_sha256'],**run['input_sha256']}.items():
            if sha(ROOT/path)!=digest:raise ValueError('Protected input drift.')
        evidence['input_sha256'].update(stage['input_sha256']);evidence['input_sha256'].update({str(p):sha(p) for p in (report_path,native_dir/'model.glb',base_dir/'report.json',base_dir/'baseline_shared.glb',stage_path,folder/'model.glb')})
        refs={r:Image.open(folder/'references'/f'{r}.png').convert('RGBA') for r in ROLES};masks={r:np.asarray(refs[r].getchannel('A')) for r in ROLES};matrices={r:np.asarray(m) for r,m in stage['fixed_matrices'].items()}
        baseline=load_paint_mesh(folder/'model.glb');baseline.apply_transform(np.asarray(base_record['placements']['baseline']['matrix']));base_clay=trimesh.load(base_dir/'baseline_shared.glb',force='mesh',process=False);original_master=trimesh.load(folder/'model-high.glb',force='mesh',process=False)
        native=load_paint_mesh(native_dir/'model.glb');oriented,winding=outward_copy(native);framed,initial=frame_master(oriented,original_master.bounds,0);candidate,fit=fit_head_placement(framed,matrices,masks);candidate.export(out/'candidate-aligned.glb');images={};renders={};geometry={}
        for key,mesh,clay in [('baseline_clay',base_clay,True),('candidate_clay',candidate,True),('baseline_paint',baseline,False),('candidate_paint',candidate,False)]:
            renderer=SurfaceRenderer(mesh,clay=clay);images[key]={};renders[key]={};geometry[key]={}
            try:
                for role in ROLES:
                    rgba=renderer.render(matrices[role],512);renders[key][role]=rgba;images[key][role]=rgba_image(rgba);geometry[key][role]=silhouette_metrics(masks[role]>128,rgba[:,:,3]>.5)
            finally:renderer.close()
        for role in ROLES:
            expected=base_record['variants']['baseline_shared']['metrics'][role]
            if any(abs(geometry['baseline_clay'][role][key]-expected[key])>1e-7 for key in ('iou','contour_pixels')):raise ValueError('Cached baseline rendering drift.')
        color={}
        for role in ROLES:
            ref=np.asarray(refs[role],dtype=float)/255;mask=binary_erosion((ref[:,:,3]>.5)&(renders['baseline_paint'][role][:,:,3]>.5)&(renders['candidate_paint'][role][:,:,3]>.5),iterations=2)
            color[role]=dict(baseline=appearance_metrics(ref,renders['baseline_paint'][role],mask),candidate=appearance_metrics(ref,renders['candidate_paint'][role],mask),fraction_reference=float(mask.sum()/max(1,(ref[:,:,3]>.5).sum())))
        decision=compare_geometry(geometry['baseline_clay'],geometry['candidate_clay'],RESERVED);before=decision['before']['mean_contour_pixels'];stable=all(geometry['candidate_clay'][r]['iou']>=geometry['baseline_clay'][r]['iou']-.005 and geometry['candidate_clay'][r]['contour_pixels']<=geometry['baseline_clay'][r]['contour_pixels']*1.05 for r in ROLES)
        decision.update(all_views_stable=stable,accepted=False,geometry_gate=bool(decision['accepted'] and decision['absolute_gain_pixels']>=max(.2,before*.1) and stable),global_promotion=False)
        unique,remap=np.unique(np.asarray(native.vertices,dtype='<f4'),axis=0,return_inverse=True);welded=trimesh.Trimesh(unique,remap[native.faces],process=False);edges=np.sort(welded.edges,axis=1);_,counts=np.unique(edges,axis=0,return_counts=True);topology=dict(indexed_closed=bool(native.is_watertight),exact_position_weld_closed=bool(welded.is_watertight),boundary_edges=int((counts==1).sum()),nonmanifold_edges=int((counts>2).sum()),inspection_only=True,source_surface_changed=False)
        record=dict(status='completed',native_run=run,placement=fit,native_to_aligned=(np.asarray(fit['matrix'])@initial).tolist(),winding=winding,topology=topology,geometry=geometry,color_common_overlap=color,decision=decision);save(out/'report.json',record);summary[case]=record;save(args.output/'summary.json',summary)
        board(out/'comparison.jpg',[('reference','Referencia'),('baseline_clay','Mestre atual'),('candidate_clay','Novo: forma'),('baseline_paint','LOD atual: cor'),('candidate_paint','Novo: cor nativa')],('front','front_left','back_right'),images,refs)
    evidence.update(status='completed',source_unchanged=all(sha(ROOT/p)==d for p,d in evidence['input_sha256'].items()));save(args.output/'manifest.json',evidence)


if __name__=='__main__':main()
