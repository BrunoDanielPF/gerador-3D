"""Fill only generic-prior holes while preserving all other existing texture pixels."""
import argparse,json,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np,trimesh
from PIL import Image,ImageDraw,ImageFont
from app.texturing import rasterize_uv,SurfaceRenderer,pose_matrix
from app.reference_views import ReferenceSetSampler
from app.local_paint import complete_local_paint,recorded_paint_masks
from app.normal_maps import tangent_mesh,export_normal_glb


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('job',type=Path);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--resolution',type=int,default=1024);args=p.parse_args();args.output.mkdir(parents=True,exist_ok=True)
    if (args.output/'report.json').exists():raise FileExistsError('Use a fresh output folder.')
    started=time.perf_counter();meta=json.loads((args.job/'metadata.json').read_text(encoding='utf-8'))
    mesh=next(iter(trimesh.load(args.job/'model.glb',force='scene',process=False).geometry.values())).copy(include_cache=True)
    views={r:(Image.open(args.job/meta['reference_images'][r]).convert('RGBA'),c,pose_matrix(c['position'],c['target'],(0,1,0),c['fov'])) for r,c in meta['reference_cameras'].items()}
    positions,normals=rasterize_uv(mesh,mesh.faces,mesh.visual.uv,np.arange(len(mesh.vertices)),args.resolution,record_faces=True)
    occupied=positions[:,:,3]>.5;points=positions[occupied,:3];n=normals[occupied,:3];n/=np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-8)
    face_ids=np.rint(normals[occupied,3]-1).astype(int)
    original=np.asarray(mesh.visual.material.baseColorTexture.convert('RGB').resize((args.resolution,args.resolution),Image.Resampling.NEAREST))[::-1].copy()
    colors=original[occupied].astype(float)/255;sampler=ReferenceSetSampler(mesh,views,precise_visibility=True);sampler.sample_surface(points,n)
    def diagnostic(name):
        path=args.job/'diagnostics'/f'model-{name}.png'
        return np.asarray(Image.open(path).convert('RGB').resize((args.resolution,args.resolution),Image.Resampling.NEAREST))[::-1] if path.exists() else None
    conflicts=diagnostic('conflicts')
    if conflicts is None:raise ValueError('No recorded observation map: completion must abstain.')
    recorded,unobserved,protected=recorded_paint_masks(conflicts,diagnostic('head-sources'),diagnostic('wheel-paint-sources'))
    observed=(sampler.last_labels>=0)&recorded[occupied]
    proposed,filled,completion=complete_local_paint(mesh,points,n,colors,observed,face_ids)
    # A non-prior pixel can be a valid regional refinement not visible to the
    # generic four-view sampler. Preserve it instead of guessing its origin.
    prior=np.uint8(np.array([.65,.42,.22])*255)/255
    eligible=(np.max(np.abs(colors-prior),axis=1)<=1/255)&unobserved[occupied]&~protected[occupied]&~observed
    changed=filled&eligible;candidate=original.copy();candidate_colors=original[occupied].copy();candidate_colors[changed]=np.uint8(np.clip(proposed[changed],0,1)*255);candidate[occupied]=candidate_colors
    report=dict(job=args.job.name,production_changed=False,resolution=args.resolution,completion=completion,
        eligible_prior_texels=int(eligible.sum()),filled_prior_texels=int(changed.sum()),filled_prior_fraction=float(changed.mean()),
        recorded_provenance_required=True,regional_diagnostic_protected_texels=int(protected[occupied].sum()),
        protected_pixels_unchanged=bool(np.array_equal(original[occupied][~changed],candidate[occupied][~changed])),
        observed_pixels_unchanged=bool(np.array_equal(original[occupied][observed],candidate[occupied][observed])),
        limitation='Both modes use the same nearest-resized existing texture. Fills are estimates from local consensus, not recovered detail. Geometric patches are not semantic identities; no source camera or mesh is changed.')
    models=[]
    for name,pixels in [('control',original),('local',candidate)]:
        image=Image.fromarray(pixels[::-1]);image.save(args.output/f'{name}.png');result=mesh.copy(include_cache=True);result.visual.material=mesh.visual.material.copy();result.visual.material.baseColorTexture=image
        export_normal_glb(tangent_mesh(result) if result.visual.material.normalTexture is not None else result,args.output/f'{name}.glb');models.append(result)
    canvas=Image.new('RGB',(1080,1730),'#151923');draw=ImageDraw.Draw(canvas);font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',22)
    draw.text((15,10),'Mesma geometria, câmeras e textura-base · apenas lacunas locais',font=font,fill='white');draw.text((15,48),'Controle',font=font,fill='white');draw.text((555,48),'Preenchimento estimado',font=font,fill='white')
    target=mesh.bounds.mean(axis=0);renderers=[SurfaceRenderer(m) for m in models];visible=[]
    try:
        for row,direction in enumerate(([1,.4,-1],[-1,.4,-1],[1,.4,1])):
            direction=np.asarray(direction);eye=target+direction/np.linalg.norm(direction)*float(mesh.extents.max())*2.2;matrix=pose_matrix(eye,target,(0,1,0),40);renders=[]
            for col,renderer in enumerate(renderers):
                render=renderer.render(matrix,512);renders.append(render);rgba=Image.fromarray(np.uint8(np.clip(render,0,1)*255));tile=Image.new('RGB',(512,512),'#eee9df');tile.paste(rgba,mask=rgba.getchannel('A'));canvas.paste(tile,(10+col*540,85+row*540));rgba.save(args.output/f'view-{row}-{col}.png')
            mask=renders[0][:,:,3]>.5;visible.append(dict(view=row,changed_visible_fraction=float((np.max(np.abs(renders[0][:,:,:3]-renders[1][:,:,:3]),axis=2)[mask]>1/255).mean())))
    finally:
        for renderer in renderers:renderer.close()
    report['visible_changes']=visible;report['seconds']=round(time.perf_counter()-started,2)
    canvas.save(args.output/'comparison-mobile.jpg',quality=94);(args.output/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report,indent=2),flush=True)


if __name__=='__main__':main()
