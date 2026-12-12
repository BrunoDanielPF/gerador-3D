"""Compare three appearance strategies on identical cached head geometry."""
import argparse,json,os,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT));os.environ['HF_HUB_OFFLINE']='1'
import numpy as np,trimesh
from PIL import Image
from app.neural_head_color import query_colors,colored_copy
from app.reference_views import ReferenceSetSampler
from app.region_bundle import load_bundle_case
from app.texturing import SurfaceRenderer
from app.stage_quality import shared_appearance_mask,appearance_metrics
from app.generation_lock import run_exclusive
from scripts.benchmark_stage_quality import CASES,ROLES,board,rgba_image
from scripts.experiment_projective_bands import sha,save


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--source',type=Path,required=True);parser.add_argument('--axes',type=Path,required=True);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=False)
    manifest=dict(status='running',geometry_extractions=0,applied_to_production=False,code_sha256={p:sha(ROOT/p) for p in ('app/neural_head_color.py','scripts/experiment_head_color_field.py','app/reference_views.py')},input_sha256={},
        limitation='Learned appearance and optional frontal projection on one frozen TripoSR surface. Not a UV bake comparison or automatic facial identity detector. No head-body assembly; shape candidates already failed adoption gates.')
    save(args.output/'manifest.json',manifest);summary={}
    for case,ident in CASES.items():
        if case=='chest':summary[case]=dict(reason='Explicit non-face control; no neural face inference.');continue
        out=args.output/case;out.mkdir();report_path=args.axes/case/'report.json';axes=json.loads(report_path.read_text());prior=json.loads((args.source/case/'report.json').read_text());stage=json.loads((ROOT/'data/experiments/stage-quality-v4'/case/'report.json').read_text())
        for path,digest in stage['input_sha256'].items():
            if sha(ROOT/path)!=digest:raise ValueError('Original input drift.')
        native_path=args.source/case/'triposr-single-native.glb';aligned_path=args.axes/case/'triposr-single-aligned.glb';prepared_path=args.source/case/'conditioning.png'
        for path in (report_path,native_path,aligned_path,prepared_path):manifest['input_sha256'][str(path)]=sha(path)
        if sha(native_path)!=axes['variants']['triposr-single']['stats']['native_sha256'] or sha(prepared_path)!=prior['conditioning_sha256']:raise ValueError('Inference source drift.')
        native=trimesh.load(native_path,force='mesh',process=False);mesh=trimesh.load(aligned_path,force='mesh',process=False)
        transform=np.array(axes['variants']['triposr-single']['stats']['native_to_aligned']);residual=float(np.max(np.abs(trimesh.transform_points(native.vertices,transform)-mesh.vertices)))
        if residual>2e-6 or not np.array_equal(np.sort(native.faces,axis=1),np.sort(mesh.faces,axis=1)):raise ValueError('Vertex identity lost; appearance transfer forbidden.')
        print(case,'COLOR FIELD',flush=True);colors,stats=query_colors(Image.open(prepared_path).convert('RGBA'),native.vertices,notify=lambda s:print(case,s,flush=True))
        learned=colored_copy(mesh,colors);masks,_=load_bundle_case(ROOT/'data/experiments/head-bundles-v1',case,ident,ROOT)
        refs={r:Image.open(ROOT/'data/models'/ident/'references'/f'{r}.png').convert('RGBA') for r in ROLES};roles=[r for r in ROLES if r in masks];views={}
        for role in roles:
            masked=refs[role].copy();masked.putalpha(Image.fromarray(np.minimum(np.asarray(masked)[:,:,3],masks[role]).astype('uint8')));views[role]=(masked,stage['baseline_camera_records'][role],np.array(stage['fixed_matrices'][role]))
        sampler=ReferenceSetSampler(learned,views,precise_visibility=True);reference_colors=sampler.sample_surface(mesh.vertices,mesh.vertex_normals);projected=colored_copy(mesh,reference_colors)
        frontal=ReferenceSetSampler(learned,{'front':views['front']},precise_visibility=True);hybrid_colors=colors.copy();overwritten=np.zeros(len(colors),bool)
        for _,sample,weight,facing in frontal.observations(mesh.vertices,mesh.vertex_normals):
            overwritten=(weight>.002)&(facing>.35);hybrid_colors[overwritten]=sample[overwritten]
        variants=dict(learned=learned,reference=projected,front_observed=colored_copy(mesh,hybrid_colors));images={};renders={};report=dict(stats=stats,native_to_aligned_max_residual=residual,frontal_vertex_fraction=float(overwritten.mean()),projection=sampler.last_report,variants={},accepted=False,geometry_accepted=False)
        for key,colored in variants.items():
            if not np.array_equal(colored.vertices,mesh.vertices) or not np.array_equal(colored.faces,mesh.faces):raise ValueError('Geometry drift.')
            colored.export(out/f'{key}.glb');renderer=SurfaceRenderer(colored);images[key]={};renders[key]={}
            try:
                for role in ROLES:
                    rgba=renderer.render(np.array(stage['fixed_matrices'][role]),512);renders[key][role]=rgba;images[key][role]=rgba_image(rgba)
            finally:renderer.close()
        renderer=SurfaceRenderer(mesh,clay=True)
        try:positions={r:renderer.render(np.array(stage['fixed_matrices'][r]),512,positions=True) for r in roles}
        finally:renderer.close()
        for key in variants:
            metrics={}
            for role in roles:
                reference=np.asarray(views[role][0],float)/255;mask,coverage=shared_appearance_mask(reference,[positions[role]],float(mesh.extents.max()));metrics[role]=dict(**appearance_metrics(reference,renders[key][role],mask),coverage=coverage)
            report['variants'][key]=dict(metrics=metrics,geometry_exact=True,unlit=True)
        board(out/'comparison.jpg',[('reference','Referencia'),('reference_projection','Projecao multivista'),('learned','Campo aprendido'),('front_observed','Campo + frente observada')],('front','front_left','front_right'),dict(reference_projection=images['reference'],**images),refs,masks)
        board(out/'all-views.jpg',[('reference','Referencia'),('learned','Campo aprendido'),('front_observed','Campo + frente observada')],ROLES,images,refs,{r:masks.get(r,masks['front']) for r in ROLES})
        save(out/'report.json',report);summary[case]=report;save(args.output/'summary.json',summary);print(case,'COLOR COMPLETED',flush=True)
    manifest.update(status='completed',inputs_unchanged=all(sha(ROOT/p)==d for p,d in manifest['input_sha256'].items()));save(args.output/'manifest.json',manifest)


if __name__=='__main__':run_exclusive(main)
