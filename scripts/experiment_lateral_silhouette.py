"""Experimental conservative lateral silhouette carving, before UV and texture."""
import argparse,hashlib,json,math,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT))
import numpy as np,trimesh
from PIL import Image
from scipy.ndimage import distance_transform_edt,gaussian_filter,map_coordinates
from scipy.optimize import minimize
from skimage.measure import marching_cubes
from app.texturing import SurfaceRenderer

ROLE_ANGLES={'front':0,'left':-90,'back':180,'right':90}
SIDES=('left','right')
def camera(parameters,center):
    a,e=np.radians(parameters[:2]);span,h,v=parameters[2:]
    rad=np.array([np.sin(a)*np.cos(e),np.sin(e),np.cos(a)*np.cos(e)])
    right=np.cross([0,1,0],rad);right/=np.linalg.norm(right);up=np.cross(rad,right)
    t=center+right*h+up*v
    rows=np.stack([right,up,rad])
    eye=t+6*rad
    view=np.eye(4);view[:3,:3]=rows;view[:3,3]=-rows@eye
    projection=np.diag([2/span,2/span,-2/19.99,1]);projection[2,3]=-20.01/19.99
    return projection@view

def iou(a,b):
    return float((a&b).sum()/max(1,(a|b).sum()))

def fit(renderer,mesh,image,hint):
    center=mesh.bounds.mean(axis=0);size=112
    truth=np.array(image.resize((size,size),Image.Resampling.LANCZOS))[:,:,3]>127
    rows,cols=np.where(truth)
    if len(rows)<100:raise ValueError('Empty input silhouette')
    span=mesh.extents.max()/max((rows.max()-rows.min())/size,(cols.max()-cols.min())/size,.35)
    span=float(np.clip(span,2.25,5))
    def fit_at(p):
        return iou(truth,renderer.render(camera(p,center),size)[:,:,3]>.5)
    def loss(p):
        return 1-fit_at(p)+.01*((p[0]-hint)/14)**2+.018*((p[1]-16)/13)**2
    seeds=[[hint+da,e,float(np.clip(span*ds,2.25,5)),0,0] for da in (-8,0,8) for e in (12,16,23) for ds in (.9,1,1.08)]
    ranked=sorted([(loss(p),p) for p in seeds],key=lambda v:v[0])[:3]
    bounds=[(hint-14,hint+14),(6,29),(2.25,5),(-.48,.48),(-.48,.48)]
    for _,p in ranked.copy():
        r=minimize(loss,p,method='Powell',bounds=bounds,options={'maxiter':9,'maxfev':470,'xtol':.002,'ftol':.0003})
        ranked.append((float(r.fun),list(r.x)))
    _,p=min(ranked,key=lambda v:v[0]);mat=camera(p,center)
    mask=np.array(image.resize((384,384),Image.Resampling.LANCZOS))[:,:,3]>127
    fitted=iou(mask,renderer.render(mat,384)[:,:,3]>.5)
    return mat,mask,{'iou':fitted,'parameters':[float(x) for x in p]}

def masks_outside(points,matrix,mask,margin):
    clip=np.column_stack([points,np.ones(len(points))])@matrix.T
    xy=clip[:,:2]/clip[:,3:4]*np.array([.5,-.5])+.5
    in_frame=(xy[:,0]>=0)&(xy[:,0]<=1)&(xy[:,1]>=0)&(xy[:,1]<=1)
    distance=distance_transform_edt(~mask)
    vu=np.array([xy[:,1]*mask.shape[0]-.5,xy[:,0]*mask.shape[1]-.5])
    return in_frame & (map_coordinates(distance,vu,order=1,mode='nearest')>margin)

def to_mesh(grid,origin,pitch):
    # Pad before marching cubes; a boundary point is still surrounded by background.
    field=gaussian_filter(np.pad(grid,2).astype(np.float32),.56)
    v,f,_,_=marching_cubes(field,.50,spacing=(pitch,)*3,allow_degenerate=False)
    mesh=trimesh.Trimesh(v+origin-2*pitch,f,process=True)
    pieces=mesh.split(only_watertight=False)
    good=[p for p in pieces if len(p.faces)>=40]
    if not good: raise ValueError('No credible surface survived.')
    mesh=trimesh.util.concatenate(good);mesh.fix_normals(multibody=True)
    mesh.visual.vertex_colors=[147,162,177,255]
    return mesh

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('job',type=Path);ap.add_argument('--output',type=Path,required=True)
    ap.add_argument('--pitch',type=float,default=.014); args=ap.parse_args()
    if not .008<=args.pitch<=.04:raise ValueError('Bounded voxel resolution required')
    args.output.mkdir(parents=True,exist_ok=False);t=time.perf_counter()
    src=args.job/'model-high.glb'; frozen=hashlib.sha256(src.read_bytes()).hexdigest()
    mesh=next(iter(trimesh.load(src,force='scene',process=False).geometry.values()))
    if len(mesh.faces)>26000:geom=mesh.simplify_quadric_decimation(face_count=26000)
    else:geom=mesh.copy()
    geom.visual.vertex_colors=[150,166,180,255]
    rr=SurfaceRenderer(geom);reports={};chosen={}
    try:
        for role,base in ROLE_ANGLES.items():
            image=Image.open(args.job/'references'/f'{role}.png').convert('RGBA')
            a=fit(rr,geom,image,base)
            opts={'template':a}
            if role in SIDES:opts['contrario']=fit(rr,geom,image,-base)
            reports[role]={k:v[2] for k,v in opts.items()}
            chosen[role]=opts
    finally:rr.close()
    # Select one convention for both sides, not one best side per image. A small
    # advantage is ambiguous, so keep the documented original template.
    choice='template'
    normal=sum(chosen[r]['template'][2]['iou'] for r in SIDES)
    inverse=sum(chosen[r]['contrario'][2]['iou'] for r in SIDES)
    if inverse>=normal+.07:choice='contrario'
    selected={k:v[choice if k in SIDES else 'template'] for k,v in chosen.items()}
    report={'job':args.job.name,'frozen_sha256':frozen,'camera_convention':choice,'camera_candidates':reports}
    if any(selected[r][2]['iou']<.67 for r in SIDES):
        report['status']='abstained_side_calibration'
    else:
        voxel=geom.voxelized(args.pitch).fill()
        grid=voxel.matrix.copy()
        basis=voxel.transform[:3,:3];origin=voxel.transform[:3,3]
        if not np.allclose(np.diag([args.pitch]*3),basis):raise ValueError('Expected axis-aligned grid')
        ijk=np.argwhere(grid); points=ijk*args.pitch+origin
        roundtrip=to_mesh(grid,origin,args.pitch);roundtrip.export(args.output/'controle_regrade.glb',include_normals=True)
        report['original_occupied_voxels']=int(len(ijk));report['candidates']={}
        before_renderer=SurfaceRenderer(geom)
        try:
            guards={r:iou(selected[r][1],before_renderer.render(selected[r][0],384)[:,:,3]>.5) for r in ('front','back')}
        finally:before_renderer.close()
        for gap in (2.5,4.5):
            m=[]
            for role in SIDES:
                mat,mask,_=selected[role];m.append(masks_outside(points,mat,mask,gap))
            remove=m[0]&m[1]
            fraction=float(remove.mean());result={'removed_fraction':fraction}
            name=f'carve_{str(gap).replace(".","p")}'
            if not .001<=fraction<=.19:result['status']='abstained_volume'
            else:
                trial=grid.copy();trial[tuple(ijk[remove].T)]=False
                candidate=to_mesh(trial,origin,args.pitch);renderer=SurfaceRenderer(candidate)
                try:scores={r:iou(e[1],renderer.render(e[0],384)[:,:,3]>.5) for r,e in selected.items()}
                finally:renderer.close()
                preserve=all(scores[r]>=guards[r]-.025 for r in guards)
                result.update(status='candidate' if preserve and candidate.is_watertight else 'rejected_guard',
                              source_projection_iou=scores,front_back_baseline=guards,closed=bool(candidate.is_watertight),
                              triangle_count=len(candidate.faces))
                if preserve and candidate.is_watertight:candidate.export(args.output/(name+'.glb'),include_normals=True)
            report['candidates'][name]=result
        report['status']='tested'
    assert hashlib.sha256(src.read_bytes()).hexdigest()==frozen
    report['seconds']=round(time.perf_counter()-t,2)
    (args.output/'relatorio.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report),flush=True)
if __name__=='__main__':main()

