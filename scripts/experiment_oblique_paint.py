
"""Repair only unsupported paint using additional, already supplied oblique images."""
import argparse,json,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np,trimesh
from PIL import Image
from scipy.optimize import minimize
from app.reference_views import ReferenceSetSampler
from app.texturing import SurfaceRenderer,rasterize_uv,camera_matrices,pose_matrix
from app.local_paint import recorded_paint_masks
from experiment_blind_paint import texture_only_glb, PRIOR

AZ={'front_left':225,'back_left':135,'back_right':45,'front_right':315}

def fit(renderer,mesh,ref,role):
    center=mesh.bounds.mean(axis=0);extent=mesh.extents.max();az=AZ[role]
    mask=np.asarray(ref.resize((128,128),Image.Resampling.LANCZOS))[:,:,3]>127
    def metric(mat,s=128):
        pred=renderer.render(mat,s)[:,:,3]>.5
        truth=mask if s==128 else np.asarray(ref.resize((s,s),Image.Resampling.LANCZOS))[:,:,3]>127
        return float((truth&pred).sum()/max(1,(truth|pred).sum()))
    def loss(p):
        m,*_=camera_matrices(p,center)
        return 1-metric(m)+.012*((p[0]-az)/17)**2+.015*((p[1]-16)/13)**2
    candidates=[[az+da,el,extent*di,0,0] for da in [-10,0,10] for el in [12,16,24] for di in [2,2.65,3.3]]
    options=sorted([(loss(p),p) for p in candidates],key=lambda x:x[0])[:3]
    b=[(az-17,az+17),(8,29),(extent*1.55,extent*4.05),(-.36,.36),(-.36,.36)]
    for _,p in options.copy():
        x=minimize(loss,p,method='Powell',bounds=b,options=dict(maxiter=10,maxfev=500,xtol=.003,ftol=.0003))
        options.append((float(x.fun),list(x.x)))
    _,p=min(options,key=lambda x:x[0]);m,eye,target=camera_matrices(p,center)
    y=lambda v:[float(v[0]),float(v[2]),float(-v[1])]
    return dict(position=y(eye),target=y(target),fov=40,fit_iou=metric(m,384),azimuth=float(p[0]),elevation=float(p[1]))

def main():
    ar=argparse.ArgumentParser(description=__doc__);ar.add_argument('job',type=Path);ar.add_argument('--output',type=Path, required=True);ar.add_argument('--resolution',type=int,default=1536)
    a=ar.parse_args();a.output.mkdir(parents=True,exist_ok=False); start=time.perf_counter()
    path=a.job/'model.glb'
    mesh=next(iter(trimesh.load(path,force='scene',process=False).geometry.values()))
    zmesh=mesh.copy(include_cache=True);zmesh.apply_transform(trimesh.transformations.rotation_matrix(np.pi/2,[1,0,0]))
    texture=mesh.visual.material.baseColorTexture.convert('RGB')
    diag=Image.open(a.job/'diagnostics/model-conflicts.png').convert('RGB')
    assert texture.size==diag.size
    old=np.asarray(texture)[::-1].copy()
    observed,unobserved,protected=recorded_paint_masks(np.asarray(diag)[::-1])
    unsupported=unobserved&~protected&(np.max(np.abs(old.astype(np.int16)-PRIOR),axis=2)<=1)
    renderer=SurfaceRenderer(zmesh); views={}; found={}
    try:
        for role in AZ:
            ref=Image.open(a.job/'references'/f'{role}.png').convert('RGBA')
            camera=fit(renderer,zmesh,ref,role);found[role]=camera
            if camera['fit_iou']>=.75:views[role]=(ref,camera,pose_matrix(camera['position'],camera['target'],(0,1,0),40))
    finally:renderer.close()
    status=dict(job=a.job.name,cameras=found,accepted=list(views),unsupported_texels=int(unsupported.sum()),
                observed_pixels_unchanged=True,method='Oblique input images only; behind-first-hit rejected; previously observed color never touched.')
    if not views:status.update(updated=0);(a.output/'report.json').write_text(json.dumps(status,indent=2));return
    size=a.resolution
    positions,normals=rasterize_uv(mesh,mesh.faces,mesh.visual.uv,np.arange(len(mesh.vertices)),size)
    mask=positions[:,:,3]>.5
    candidate_mask=np.asarray(Image.fromarray(np.uint8(unsupported[::-1])*255).resize((size,size),Image.Resampling.NEAREST))[::-1]>0
    occupied=mask&candidate_mask
    pts=positions[occupied,:3];ns=normals[occupied,:3];ns/=np.maximum(np.linalg.norm(ns,axis=1,keepdims=True),1e-8)
    sampler=ReferenceSetSampler(mesh,views,precise_visibility=True)
    color=sampler.sample_surface(pts,ns); seen=sampler.last_labels>=0
    master=np.zeros((size,size,3),np.uint8); master[occupied]=(np.clip(color,0,1)*255).astype(np.uint8)
    support=np.zeros((size,size),np.uint8);support[occupied]=seen*255
    take=(np.asarray(Image.fromarray(support[::-1]).resize(texture.size,Image.Resampling.NEAREST))[::-1]>0)&unsupported
    fill=np.asarray(Image.fromarray(master[::-1]).resize(texture.size,Image.Resampling.NEAREST))[::-1]
    out=old.copy();out[take]=fill[take]
    assert np.array_equal(out[~unsupported],old[~unsupported])
    result=Image.fromarray(out[::-1]);result.save(a.output/'extended.png')
    texture_only_glb(path,a.output/'extended.glb',result)
    tags=np.zeros((size,size,3),np.uint8);tags[mask]=[75,75,75]
    palette=np.array([[90,90,90],[53,167,247],[233,150,40],[213,107,214],[37,196,125]])
    tags[occupied]=palette[sampler.last_labels+1]
    Image.fromarray(tags[::-1]).save(a.output/'extended-sources.png')
    status.update(updated=int(take.sum()),unknown_remaining=int((unsupported&~take).sum()),
                  changed_supported=int(np.any(out[~unsupported]!=old[~unsupported],axis=1).sum()),sampling=sampler.last_report,seconds=round(time.perf_counter()-start,2))
    (a.output/'report.json').write_text(json.dumps(status,indent=2),encoding='utf-8')
    print(json.dumps(status),flush=True)
if __name__=='__main__':main()

