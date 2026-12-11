"""Generate a separate regional master from actual accepted head crops."""
import argparse,hashlib,json,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np,trimesh,torch
from PIL import Image,ImageDraw
from scipy.optimize import minimize
from app.head_crops import head_crop_contract,connected_upper_surface
from app.region_masks import load_region_masks
from app.head_projection import HeadRegion
from app.region_bundle import load_bundle_case,component_presence,screen_component_support
from app.geometry import generate_hunyuan,clean_fragments
from app.texturing import SurfaceRenderer
from app.stage_quality import silhouette_metrics
from app.shape_bands import screen_shape
from app.generation_lock import run_exclusive
from scripts.benchmark_stage_quality import CASES,ROLES,board,rgba_image


def save(p,r):Path(p).write_text(json.dumps(r,indent=2,allow_nan=False),encoding='utf-8')
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def place(mesh,matrices,masks,roles,center,extent):
    proxy=mesh.simplify_quadric_decimation(face_count=8000) if len(mesh.faces)>8000 else mesh.copy();vertices=proxy.vertices.copy();normals=proxy.vertex_normals.copy();renderer=SurfaceRenderer(proxy,clay=True)
    expected={r:np.asarray(Image.fromarray(np.uint8(masks[r]>128)*255).resize((128,128),Image.Resampling.NEAREST))>128 for r in roles}
    def move(points,p):return (points-center)*p[3]+center+p[:3]
    def objective(p):
        with renderer.ctx:renderer.buffer.write(np.c_[move(vertices,p),normals].astype('f4').tobytes())
        values=[]
        for role in roles:
            a=renderer.render(matrices[role],128)[:,:,3]>.5;b=expected[role];values.append(1-float((a&b).sum()/max(1,(a|b).sum())))
        return float(np.mean(values)+.0001*np.sum(np.r_[p[:3]/extent,(p[3]-1)]**2))
    try:
        initial=np.array([0.,0.,0.,1.]);before=objective(initial);result=minimize(objective,initial,method='Powell',bounds=[(-extent*.25,extent*.25)]*3+[(.6,1.4)],options=dict(maxfev=1000,maxiter=20,xtol=.0002,ftol=.0001));parameters=result.x if result.fun<before else initial
    finally:renderer.close()
    output=mesh.copy();output.vertices=move(mesh.vertices,parameters)
    return output,dict(parameters=parameters.tolist(),optimizer_success=bool(result.success),training_roles=list(roles),evaluations=int(result.nfev),camera_changed=False)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--reuse-generated',type=Path);p.add_argument('--bundles',type=Path);p.add_argument('--allow-face-core-study',action='store_true');p.add_argument('--variant',choices=('turbo','standard'),default='turbo');p.add_argument('--steps',type=int);args=p.parse_args()
    steps=args.steps if args.steps is not None else (30 if args.variant=='standard' else 8)
    if not 1<=steps<=100:p.error('Steps must be between 1 and 100.')
    if not args.bundles and not args.allow_face_core_study:p.error('Supply --bundles for head reconstruction; --allow-face-core-study is only for explicit legacy research.')
    args.output.mkdir(parents=True,exist_ok=False);summary={}
    for case,ident in CASES.items():
        folder=ROOT/'data/models'/ident;out=args.output/case;out.mkdir();baseline=json.loads((ROOT/'data/experiments/stage-quality-v4'/case/'report.json').read_text(encoding='utf-8'));report=dict(source=ident,applied_to_final_model=False,head_assembled=False,new_inference_executed=False,inference_profile=dict(variant=args.variant,steps=steps,resolution=256,triangle_budget=None))
        def record():
            report['source_unchanged']=all(sha(ROOT/f)==v for f,v in baseline['input_sha256'].items());save(out/'report.json',report);summary[case]=report;save(args.output/'summary.json',summary)
        if any(sha(ROOT/f)!=v for f,v in baseline['input_sha256'].items()):raise ValueError('Frozen source input drifted.')
        if args.bundles:
            masks,bundle=load_bundle_case(args.bundles,case,ident,ROOT);front=bundle['views'].get('front',{});front_head=front.get('head');alpha=np.asarray(Image.open(folder/'references/front.png'))[:,:,3];yy,xx=np.nonzero(alpha>128);area=max(1,np.ptp(xx)*np.ptp(yy));relative=float(np.prod(np.asarray(front_head['box'])[2:]-front_head['box'][:2])/area) if front_head else 1.
            report.update(region_intent='head_bundle_candidate',bundle_report_sha256=sha(args.bundles/case/'report.json'),bundle_manifest_sha256=sha(args.bundles/'manifest.json'))
        else:
            if not baseline['head_evidence']['valid']:
                report['contract']=dict(accepted=False,reason=baseline['head_evidence']['reason']);record();print(case,'ABSTAIN identity',flush=True);continue
            masks=load_region_masks(folder/'diagnostics/regions');relative=baseline['head_evidence']['head_box_relative_area'];report['region_intent']='legacy_face_core_study'
        contract=head_crop_contract(masks,relative);report['contract']=contract
        if not contract['accepted']:record();print(case,'ABSTAIN mask extent',contract,flush=True);continue
        refs={r:Image.open(folder/'references'/f'{r}.png').convert('RGBA') for r in ROLES};conditioning={};crop_dir=out/'conditioning';crop_dir.mkdir();sheet=Image.new('RGB',(512*len(contract['roles']),540),'white');draw=ImageDraw.Draw(sheet)
        for i,role in enumerate(contract['roles']):
            rgba=np.array(refs[role]);rgba[:,:,3]=np.minimum(rgba[:,:,3],np.uint8(masks[role]>128)*255);image=Image.fromarray(rgba);image.save(crop_dir/f'{role}.png');conditioning[role]=image
            crop=image.crop(image.getbbox());crop.thumbnail((480,480));sheet.paste(crop,(i*512+(512-crop.width)//2,30),crop);draw.text((i*512+8,5),role,fill='black')
        sheet.save(out/'conditioning.jpg',quality=94)
        matrices={r:np.asarray(m) for r,m in baseline['fixed_matrices'].items()};parts=json.loads((folder/'parts.json').read_text(encoding='utf-8'));views={r:(refs[r],baseline['baseline_camera_records'][r],matrices[r]) for r in ('front','left','right')};master=trimesh.load(folder/'model-high.glb',force='mesh',process=False);region=HeadRegion(views,parts['detections'],region_masks=masks)
        if args.bundles:region.boxes=[(r,np.asarray(Image.fromarray(masks[r]).getbbox()),matrices[r]) for r in ('front','left','right') if r in masks]
        chosen=region.mask(master.triangles_center)
        if chosen.sum()<12 or chosen.mean()>.4:raise ValueError('Implausible original head region.')
        selection=master.submesh([chosen],append=True)
        # Projection-mask intersections cut holes through the old skull/hat.
        # Use a single horizontal neck cut and connected upper component.
        old_head=connected_upper_surface(master,selection.bounds[0,1])
        report['baseline_extraction']=dict(method='Single neck-height face cut and largest connected upper surface; no projection-mask clipping of interior face/hat surfaces.',plane_y=float(selection.bounds[0,1]),open_neck=True,old_head_triangles=len(old_head.faces))
        hashes={r:sha(crop_dir/f'{r}.png') for r in conditioning};started=time.monotonic()
        if args.reuse_generated:
            previous=args.reuse_generated/case;cached=json.loads((previous/'report.json').read_text(encoding='utf-8'))
            if cached['source']!=ident or cached['conditioning_sha256']!=hashes:raise ValueError('Cached neural inference belongs to different crops.')
            expected='hunyuan3d-dit-v2-mv'+('-turbo' if args.variant=='turbo' else '')
            if cached['engine']['weights_subfolder']!=expected or cached['engine']['shape_steps']!=steps:raise ValueError('Cached inference uses a different profile.')
            generated=trimesh.load(previous/'head-raw.glb',force='mesh',process=False);engine=cached['engine'];report.update(inference_reused_from=str(previous),reused_raw_sha256=sha(previous/'head-raw.glb'),original_stage_seconds=cached['seconds_neural'],original_peak_torch_allocated_mb=cached['peak_torch_allocated_mb'])
        else:
            torch.cuda.reset_peak_memory_stats();print(case,'GENERATING head',list(conditioning),flush=True)
            generated,engine=generate_hunyuan(conditioning,256,steps,multiview=True,multiview_variant=args.variant,shared_scale_extents=contract['extents'],notify=lambda s:print(s,flush=True));generated=clean_fragments(generated);report.update(new_inference_executed=True,seconds_neural=round(time.monotonic()-started,2),peak_torch_allocated_mb=round(torch.cuda.max_memory_allocated()/1024**2,2))
        generated.export(out/'head-raw.glb');report.update(engine=engine,conditioning_sha256=hashes)
        center=old_head.bounds.mean(0);extent=float(old_head.extents.max());generated.vertices=(generated.vertices-generated.bounds.mean(0))*(extent/generated.extents.max())+center
        models={};metrics={};images={};placement={};component_support={}
        for key,mesh in [('old',old_head),('regional',generated)]:
            models[key],placement[key]=place(mesh,matrices,masks,contract['roles'],center,extent);models[key].export(out/(key+'-head.glb'));metrics[key]={};images[key]={};component_support[key]={};renderer=SurfaceRenderer(models[key],clay=True)
            try:
                for role in masks:
                    if role not in matrices:continue
                    rgba=renderer.render(matrices[role],512);metrics[key][role]=silhouette_metrics(masks[role]>128,rgba[:,:,3]>.5);images[key][role]=rgba_image(rgba)
                    if args.bundles:component_support[key][role]=component_presence(rgba[:,:,3]>.5,bundle['views'][role]['component_segmentation'])
            finally:renderer.close()
        heldout=[r for r in metrics['old'] if r not in contract['roles']];before=np.mean([metrics['old'][r]['contour_pixels'] for r in heldout]);after=np.mean([metrics['regional'][r]['contour_pixels'] for r in heldout]);stable=all(metrics['regional'][r]['contour_pixels']<=metrics['old'][r]['contour_pixels']*1.05 and metrics['regional'][r]['iou']>=metrics['old'][r]['iou']-.005 for r in metrics['old'])
        contour_accepted=bool(len(heldout)>=2 and before-after>=max(.2,before*.05) and stable and all(p['optimizer_success'] for p in placement.values()) and generated.is_watertight)
        observations=[component_support['regional'][r] for r in heldout] if args.bundles else []
        support_screen=screen_component_support(observations);total=support_screen['total'];covered=support_screen['covered']
        support_accepted=support_screen['accepted'] if args.bundles else None
        accepted=bool(contour_accepted and (support_accepted if args.bundles else True))
        report.update(placement=placement,metrics=metrics,component_support=component_support,heldout_roles=heldout,decision=dict(accepted=accepted,contour_accepted=contour_accepted,component_support_accepted=support_accepted,reserved_component_points=total,reserved_component_points_covered=covered,reserved_before_pixels=float(before),reserved_after_pixels=float(after),all_views_stable=bool(stable),global_promotion=False),limitation='Regional generation and independently fitted bounded placement; component-center support is necessary, not semantic approval. No assembly, head UVs, texturing or anatomical point guarantee.')
        board(out/'comparison.jpg',[('reference','Referencia'),('old','Cabeca mestre anterior'),('regional','Cabeca regional nova')],heldout,images,refs,masks);record();print(case,'HEAD RESULT',report['decision'],flush=True)


if __name__=='__main__':run_exclusive(main)
