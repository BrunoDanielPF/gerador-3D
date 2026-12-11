"""Predefined two-strength geometry-only depth transfer on all four native controls."""
import argparse,hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np,trimesh
from PIL import Image
from app.projective_depth import area_depth_span,transfer_depth
from app.master_benchmark import compare_geometry
from app.stage_quality import silhouette_metrics
from app.texturing import SurfaceRenderer
from app.generation_lock import run_exclusive
from scripts.benchmark_stage_quality import CASES,ROLES,board,rgba_image


def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(p,value):Path(p).write_text(json.dumps(value,indent=2,allow_nan=False),encoding='utf-8')


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--masters',type=Path,required=True);p.add_argument('--output',type=Path,required=True);args=p.parse_args();args.output.mkdir(parents=True,exist_ok=False)
    parent=json.loads((args.masters/'manifest.json').read_text(encoding='utf-8'))
    if parent['status']!='completed' or not parent['source_unchanged']:raise ValueError('Completed architecture controls required.')
    for path,digest in {**parent['input_sha256'],**parent['code_sha256']}.items():
        if sha(ROOT/path)!=digest:raise ValueError('Architecture input/code drift: '+path)
    manifest=dict(status='running',parent=str(args.masters),parent_sha256=sha(args.masters/'manifest.json'),input_sha256=dict(parent['input_sha256']),
        code_sha256={f:sha(ROOT/f) for f in ('app/projective_depth.py','scripts/experiment_projective_depth.py')},
        source='TripoSR native aligned master',prior='Hunyuan 2mini native aligned master',conditioning_roles=['front'],reserved_roles=[r for r in ROLES if r!='front'],
        factor_bounds=[.75,1.5],strengths=[.25,.5],displacement_fraction_limit=.05,frontal_vertex_error_limit_pixels=.0001,frontal_mask_iou_limit=.9995,
        selection='Depth span ratio from the two geometries only; reserved reference pixels do not choose factor or strengths.',new_neural_inference=False,applied_to_production=False,known_development_cases=True)
    save(args.output/'manifest.json',manifest);summary={}
    for case,ident in CASES.items():
        out=args.output/case;out.mkdir();base_path=args.masters/case/'triposr-single/native-aligned.glb';prior_path=args.masters/case/'hunyuan-mini-single/native-aligned.glb'
        for path in (base_path,prior_path):manifest['input_sha256'][str(path)]=sha(path)
        base=trimesh.load(base_path,force='mesh',process=False);prior=trimesh.load(prior_path,force='mesh',process=False);folder=ROOT/'data/models'/ident;baseline_path=ROOT/'data/experiments/stage-quality-v4'/case/'report.json';baseline=json.loads(baseline_path.read_text(encoding='utf-8'));matrices={r:np.asarray(m) for r,m in baseline['fixed_matrices'].items()};eye=baseline['baseline_camera_records']['front']['position'];refs={r:Image.open(folder/'references'/f'{r}.png').convert('RGBA') for r in ROLES}
        a=area_depth_span(base,matrices['front']);b=area_depth_span(prior,matrices['front']);factor=float(np.clip(b['span']/a['span'],.75,1.5));report=dict(source=ident,base_span=a,prior_span=b,factor_unclipped=b['span']/a['span'],factor=factor,variants={},applied_to_final_model=False);images={};front_masks={}
        for key,strength in [('base',None),('quarter',.25),('half',.5)]:
            mesh=base.copy();stats=None
            if strength is not None:mesh,stats=transfer_depth(base,matrices['front'],eye,factor,strength)
            mesh.export(out/f'{key}.glb');metrics={};images[key]={};renderer=SurfaceRenderer(mesh,clay=True)
            try:
                for role in ROLES:
                    rgba=renderer.render(matrices[role],512);metrics[role]=silhouette_metrics(np.asarray(refs[role])[:,:,3]>128,rgba[:,:,3]>.5);images[key][role]=rgba_image(rgba)
                    if role=='front':front_masks[key]=rgba[:,:,3]>.5
            finally:renderer.close()
            item=dict(metrics=metrics,geometry=stats);report['variants'][key]=item
            if strength is not None:
                decision=compare_geometry(report['variants']['base']['metrics'],metrics,manifest['reserved_roles']);before=front_masks['base'];after=front_masks[key];front_iou=float((before&after).sum()/max(1,(before|after).sum()));front_pass=front_iou>=.9995 and stats['maximum_frontal_vertex_error_pixels']<=.0001
                decision.update(frontal_mask_iou=front_iou,frontal_projection_passed=front_pass,accepted=bool(decision['accepted'] and front_pass and stats['ground_band_exact'] and stats['quality']['accepted']),global_promotion=False)
                item['decision']=decision;print(case,key,'factor',round(factor,3),decision,flush=True)
        report['source_unchanged']=all(sha(ROOT/path)==digest for path,digest in baseline['input_sha256'].items());summary[case]=report;save(out/'report.json',report);save(args.output/'summary.json',summary)
        board(out/'comparison.jpg',[('reference','Referencia'),('base','TripoSR: controle'),('quarter','Profundidade 25%'),('half','Profundidade 50%')],('front','front_left','back_right'),images,refs)
    manifest.update(status='completed',source_unchanged=all(sha(ROOT/path)==digest for path,digest in manifest['input_sha256'].items()));save(args.output/'manifest.json',manifest)


if __name__=='__main__':run_exclusive(main)
