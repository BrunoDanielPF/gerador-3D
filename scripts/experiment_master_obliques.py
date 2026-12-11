"""Separate master deformation from observed oblique paint source trials."""
import argparse,hashlib,json,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np,trimesh
from PIL import Image
from scipy.optimize import minimize
from scipy.ndimage import map_coordinates,binary_dilation,binary_erosion
from app.shape_bands import deform_height_bands,screen_shape
from app.oblique_sources import coherent_oblique_sources,screen_paint,needs_head_protection
from app.stage_quality import silhouette_metrics,appearance_metrics
from app.surface_anchors import deformation_quality
from app.texturing import SurfaceRenderer,rasterize_uv
from app.asset_attributes import load_paint_mesh,replace_base_color_texture
from app.local_paint import surface_patches,recorded_paint_masks
from app.body_paint import artwork_guard
from app.reference_views import ReferenceSetSampler
from app.generation_lock import run_exclusive
from app.head_projection import HeadRegion
from scripts.benchmark_stage_quality import CASES,ROLES,TRAINING,board,rgba_image


def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(p,r):Path(p).write_text(json.dumps(r,indent=2,allow_nan=False),encoding='utf-8')


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);args=p.parse_args();args.output.mkdir(parents=True,exist_ok=False)
    summary={};manifest=dict(status='running',code_sha256={f:sha(ROOT/f) for f in ['app/shape_bands.py','app/oblique_sources.py','scripts/experiment_master_obliques.py']},shape=dict(training=list(TRAINING),parameters=6,limit=.08,max_evaluations=1000),paint=dict(folds=[['front_left','back_left'],['front_right','back_right']],maximum_channel_change=.06),applied_to_final_model=False);save(args.output/'manifest.json',manifest)
    try:
        for case,ident in CASES.items():
            started=time.monotonic();folder=ROOT/'data/models'/ident;out=args.output/case;out.mkdir();baseline=json.loads((ROOT/'data/experiments/stage-quality-v4'/case/'report.json').read_text(encoding='utf-8'))
            if baseline['source']!=ident or any(sha(ROOT/f)!=v for f,v in baseline['input_sha256'].items()):raise ValueError('Frozen E00 input drifted.')
            matrices={r:np.asarray(m) for r,m in baseline['fixed_matrices'].items()};refs={r:Image.open(folder/'references'/f'{r}.png').convert('RGBA') for r in ROLES};ref_arrays={r:np.asarray(im,float)/255 for r,im in refs.items()}
            report=dict(source=ident,input_sha256=dict(baseline['input_sha256']),shape={},paint={},applied_to_final_model=False);save(out/'report.json',report)
            master=trimesh.load(folder/'model-high.glb',force='mesh',process=False);bounds=master.bounds.copy();proxy=master.simplify_quadric_decimation(face_count=8000);original=proxy.vertices.copy();normal=proxy.vertex_normals.copy();renderer=SurfaceRenderer(proxy,clay=True)
            masks={r:np.asarray(refs[r].resize((96,96),Image.Resampling.LANCZOS))[:,:,3]>128 for r in TRAINING}
            def objective(parameters):
                moved=deform_height_bands(original,bounds,parameters)
                with renderer.ctx:renderer.buffer.write(np.column_stack([moved,normal]).astype('f4').tobytes())
                scores=[]
                for role in TRAINING:
                    a=renderer.render(matrices[role],96)[:,:,3]>.5;b=masks[role];scores.append(1-float((a&b).sum()/max(1,(a|b).sum())))
                return float(np.mean(scores)+.0005*np.sum((parameters/.08)**2))
            try:
                zero=np.zeros(6);initial=objective(zero);result=minimize(objective,zero,method='Powell',bounds=[(-.08,.08)]*6,options=dict(maxfev=1000,maxiter=20,xtol=.0005,ftol=.0001));parameters=result.x if result.fun<initial else zero
            finally:renderer.close()
            candidate=master.copy();candidate.vertices=deform_height_bands(master.vertices,bounds,parameters);quality=deformation_quality(master,candidate);quality['closed']=bool(candidate.is_watertight and candidate.is_winding_consistent)
            shapes={};images={}
            for key,mesh in [('master',master),('shape',candidate)]:
                shapes[key]={};images[key]={};renderer=SurfaceRenderer(mesh,clay=True)
                try:
                    for role in ROLES:
                        rendered=renderer.render(matrices[role],512);shapes[key][role]=silhouette_metrics(ref_arrays[role][:,:,3]>.5,rendered[:,:,3]>.5);images[key][role]=rgba_image(rendered)
                finally:renderer.close()
            decision=screen_shape(shapes['master'],shapes['shape'],quality['accepted'] and quality['closed'] and bool(result.success))
            report['shape']=dict(parameters=parameters.tolist(),optimizer_success=bool(result.success),evaluations=int(result.nfev),quality=quality,views=shapes,decision=decision,limitation='Smooth height-band x/depth scaling only; no semantic component identity, new inference or independent camera fit.')
            candidate.export(out/'shape-candidate.glb');board(out/'shape-comparison.jpg',[('reference','Referencia'),('master','Mestre anterior'),('shape','Mestre ajustado')],('front_left','back_left','back_right','front_right'),images,refs);save(out/'report.json',report);print(case,'SHAPE',decision,flush=True)
            # Paint stays on the original LOD 0, to isolate shape from color.
            mesh=load_paint_mesh(folder/'model.glb');texture=mesh.visual.material.baseColorTexture.convert('RGB');base=np.asarray(texture).copy();resolution=texture.width;diag=folder/'diagnostics'
            for filename in ('model-conflicts.png','model-head-sources.png','model-wheel-paint-sources.png'):
                path=diag/filename
                if path.exists():report['input_sha256'][str(path.relative_to(ROOT)).replace('\\','/')]=sha(path)
            conflict=np.asarray(Image.open(diag/'model-conflicts.png').convert('RGB'));extras=[]
            for filename in ('model-head-sources.png','model-wheel-paint-sources.png'):
                path=diag/filename;extras.append(np.asarray(Image.open(path).convert('RGB')) if path.exists() else None)
            observed,unknown,semantic=recorded_paint_masks(conflict,*extras);protected=binary_dilation(semantic|artwork_guard(texture),iterations=2)
            pos,norm=rasterize_uv(mesh,mesh.faces,mesh.visual.uv,np.arange(len(mesh.vertices)),resolution,record_faces=True);pos,norm=pos[::-1],norm[::-1];occupied=pos[:,:,3]>.5;protected|=~binary_erosion(occupied,iterations=2)
            if needs_head_protection(baseline['settings']) and (folder/'parts.json').exists():
                parts=json.loads((folder/'parts.json').read_text(encoding='utf-8'));head_views={r:(refs[r],baseline['baseline_camera_records'][r],matrices[r]) for r in ('front','left','right')};head=HeadRegion(head_views,parts['detections']);head_points=head.mask(pos[occupied,:3]);protected[occupied]|=head_points;report['head_hypothesis_protected_texels']=int(head_points.sum())
            eligible=occupied&observed&~protected;pixels=np.flatnonzero(eligible);points=pos[eligible,:3];normals=norm[eligible,:3];normals/=np.maximum(np.linalg.norm(normals,axis=1,keepdims=True),1e-8);faces=np.rint(norm[eligible,3]-1).astype(int);patches=surface_patches(mesh)[faces]
            initial_colors=base[eligible]/255;before={};original_images={};renderer=SurfaceRenderer(mesh)
            try:
                for role in ROLES:
                    rgba=renderer.render(matrices[role],512);mask=binary_erosion((rgba[:,:,3]>.5)&(ref_arrays[role][:,:,3]>.5),iterations=2);before[role]=appearance_metrics(ref_arrays[role],rgba,mask)['rgb_mae'];original_images[role]=rgba_image(rgba)
            finally:renderer.close()
            # Rebuild physical eye/target positions from E00 Y-up camera records.
            cameras=baseline['baseline_camera_records']
            for fold,obliques,heldout in [('left',('front_left','back_left'),('front_right','back_right')),('right',('front_right','back_right'),('front_left','back_left'))]:
                roles=(*TRAINING,*obliques);views={r:(refs[r],cameras[r],matrices[r]) for r in roles};sampler=ReferenceSetSampler(mesh,views,precise_visibility=True);colors=[];weights=[];art=[]
                for role,color,weight,facing in sampler.observations(points,normals):
                    clip=np.c_[points,np.ones(len(points))]@matrices[role].T;xy=(clip[:,:2]/clip[:,3:4]*[.5,-.5]+.5)*511;guard=map_coordinates(artwork_guard(refs[role]).astype(float),[xy[:,1],xy[:,0]],order=0,mode='constant',cval=1)>.5
                    colors.append(color);weights.append(weight);art.append(guard)
                result_colors,selected,stats=coherent_oblique_sources(initial_colors,colors,weights,art,patches,[roles.index(r) for r in obliques]);paint=base.copy();paint.reshape(-1,3)[pixels[selected]]=np.uint8(np.rint(result_colors[selected]*255));changed=np.any(paint!=base,axis=2)
                if changed[protected|~observed].any():raise RuntimeError('Protected or unobserved texels changed.')
                target=out/('paint-'+fold+'.glb');replace_base_color_texture(folder/'model.glb',target,Image.fromarray(paint));paint_mesh=load_paint_mesh(target)
                if not all(np.array_equal(a,b) for a,b in [(mesh.vertices,paint_mesh.vertices),(mesh.faces,paint_mesh.faces),(mesh.visual.uv,paint_mesh.visual.uv)]):raise RuntimeError('Paint changed geometry or UVs.')
                after={};views_images={'before':original_images,'after':{}};renderer=SurfaceRenderer(paint_mesh)
                try:
                    for role in ROLES:
                        rgba=renderer.render(matrices[role],512);mask=binary_erosion((rgba[:,:,3]>.5)&(ref_arrays[role][:,:,3]>.5),iterations=2);after[role]=appearance_metrics(ref_arrays[role],rgba,mask)['rgb_mae'];views_images['after'][role]=rgba_image(rgba)
                finally:renderer.close()
                decision=screen_paint(before,after,heldout,int(changed.sum()),True);report['paint'][fold]=dict(training_roles=list(roles),heldout_roles=list(heldout),edited_texels=int(changed.sum()),eligible_texels=len(pixels),stats=stats,before=before,after=after,decision=decision,geometry_and_uv_unchanged=True,protected_pixels_unchanged=True,unobserved_pixels_unchanged=True)
                board(out/('paint-'+fold+'-comparison.jpg'),[('reference','Referencia'),('before','Pintura anterior'),('after','Pintura teste')],heldout,views_images,refs);print(case,'PAINT',fold,int(changed.sum()),decision,flush=True);save(out/'report.json',report)
            report.update(seconds=round(time.monotonic()-started,2),source_unchanged=all(sha(ROOT/f)==v for f,v in report['input_sha256'].items()));save(out/'report.json',report);summary[case]=report;save(args.output/'summary.json',summary)
        manifest['status']='completed'
    except BaseException as error:manifest.update(status='failed',error=str(error));raise
    finally:save(args.output/'manifest.json',manifest)


if __name__=='__main__':run_exclusive(main)
