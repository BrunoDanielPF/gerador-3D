"""Re-evaluate cached color fields with audited winding and held-out obliques."""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np,trimesh
from PIL import Image
from app.neural_head_color import colored_copy
from app.surface_orientation import orient_visible_components
from app.reference_views import ReferenceSetSampler
from app.region_bundle import load_bundle_case
from app.texturing import SurfaceRenderer
from app.stage_quality import shared_appearance_mask,appearance_metrics
from scripts.benchmark_stage_quality import CASES,ROLES,RESERVED,board,rgba_image
from scripts.experiment_projective_bands import sha,save


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--source',type=Path,required=True);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=False)
    parent=json.loads((args.source/'manifest.json').read_text());inputs=dict(parent['input_sha256'])
    for path,digest in {**inputs,**parent['code_sha256']}.items():
        if sha(ROOT/path)!=digest:raise ValueError('Color field source drift: '+path)
    manifest=dict(status='running',input_sha256=inputs,code_sha256={p:sha(ROOT/p) for p in ('scripts/audit_head_color_orientation.py','app/surface_orientation.py','app/reference_views.py')},neural_inferences=0,applied_to_production=False,
        conditioning=['front'],projection_training=['front','left','back','right'],reserved=list(RESERVED),
        limitation='Same surface and vertex RGB samples as prior color-field pilot. Winding corrected conservatively using first hits from cardinal cameras only. Three methods use different information: projection has up to four references; field and hybrid only front. Numerical RGB and visible coverage do not establish facial identity or shape fidelity.')
    summary={};save(args.output/'manifest.json',manifest)
    for case,ident in CASES.items():
        if case=='chest':summary[case]=dict(reason='Explicit non-face control.');continue
        out=args.output/case;out.mkdir();source=args.source/case/'learned.glb';inputs[str(source)]=sha(source);raw=trimesh.load(source,force='mesh',process=False)
        stage=json.loads((ROOT/'data/experiments/stage-quality-v4'/case/'report.json').read_text());masks,_=load_bundle_case(ROOT/'data/experiments/head-bundles-v1',case,ident,ROOT)
        for path,digest in stage['input_sha256'].items():
            if sha(ROOT/path)!=digest:raise ValueError('Original source drift.')
        roles=[r for r in ROLES if r in masks];training=[r for r in roles if r not in RESERVED];reserved=[r for r in roles if r in RESERVED]
        mesh,orientation=orient_visible_components(raw,[stage['baseline_camera_records'][r]['position'] for r in training]);colors=np.array(raw.visual.vertex_colors[:,:3],float)/255
        refs={r:Image.open(ROOT/'data/models'/ident/'references'/f'{r}.png').convert('RGBA') for r in ROLES};views={}
        for role in roles:
            masked=refs[role].copy();masked.putalpha(Image.fromarray(np.minimum(np.asarray(masked)[:,:,3],masks[role]).astype('uint8')));views[role]=(masked,stage['baseline_camera_records'][role],np.array(stage['fixed_matrices'][role]))
        sampler=ReferenceSetSampler(mesh,{r:views[r] for r in training},precise_visibility=True);projected=colored_copy(mesh,sampler.sample_surface(mesh.vertices,mesh.vertex_normals))
        frontal=ReferenceSetSampler(mesh,{'front':views['front']},precise_visibility=True);hybrid=colors.copy();selected=np.zeros(len(colors),bool)
        for _,sample,weight,facing in frontal.observations(mesh.vertices,mesh.vertex_normals):selected=(weight>.002)&(facing>.35);hybrid[selected]=sample[selected]
        variants=dict(reference=projected,learned=colored_copy(mesh,colors),front_observed=colored_copy(mesh,hybrid));images={};renders={};report=dict(orientation=orientation,frontal_vertex_fraction=float(selected.mean()),training_roles=training,reserved_roles=reserved,projection=sampler.last_report,variants={},accepted=False,geometry_accepted=False)
        renderer=SurfaceRenderer(mesh,clay=True)
        try:positions={r:renderer.render(np.array(stage['fixed_matrices'][r]),512,positions=True) for r in roles}
        finally:renderer.close()
        for key,painted in variants.items():
            painted.export(out/f'{key}.glb');renderer=SurfaceRenderer(painted);images[key]={};metrics={}
            try:
                for role in ROLES:
                    rgba=renderer.render(np.array(stage['fixed_matrices'][role]),512);images[key][role]=rgba_image(rgba)
                    if role in roles:
                        reference=np.asarray(views[role][0],float)/255;mask,coverage=shared_appearance_mask(reference,[positions[role]],float(mesh.extents.max()));metrics[role]=dict(**appearance_metrics(reference,rgba,mask),coverage=coverage)
            finally:renderer.close()
            held=[metrics[r]['rgb_mae'] for r in reserved if metrics[r]['valid']];report['variants'][key]=dict(metrics=metrics,reserved_mean_rgb=float(np.mean(held)) if held else None,reserved_complete=len(held)==len(reserved),geometry_surface_exact=True)
        columns=[('reference','Referencia'),('reference_projection','Projecao: cardinais'),('learned','Campo aprendido'),('front_observed','Campo + frente observada')];display=dict(reference_projection=images['reference'],**images)
        board(out/'comparison.jpg',columns,('front','front_left','front_right'),display,refs,masks)
        # Unmasked full-frame renders avoid presenting a borrowed frontal crop as a measured rear ROI.
        board(out/'all-views.jpg',columns,ROLES,display,refs)
        save(out/'report.json',report);summary[case]=report;save(args.output/'summary.json',summary)
        print(case,'ORIENTATION',orientation['reversed_faces'],'RGB',{k:v['reserved_mean_rgb'] for k,v in report['variants'].items()},flush=True)
    manifest.update(status='completed',source_unchanged=all(sha(ROOT/p)==d for p,d in inputs.items()));save(args.output/'manifest.json',manifest)


if __name__=='__main__':main()
