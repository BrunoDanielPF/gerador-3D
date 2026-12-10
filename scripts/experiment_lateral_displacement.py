"""Refine only out-of-silhouette vertices, preserving the original mesh topology."""
import argparse,hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'scripts'))
import numpy as np,trimesh
from scipy.ndimage import distance_transform_edt
from PIL import Image
from app.texturing import SurfaceRenderer
from experiment_lateral_silhouette import camera,iou
def vectors(points,matrix,mask):
    clip=np.column_stack([points,np.ones(len(points))])@matrix.T
    ndc=clip[:,:2]
    pixel=ndc*np.array([.5,-.5])+.5
    h,w=mask.shape
    xy=pixel*np.array([w,h])-.5
    idx=np.rint(xy).astype(int)
    valid=np.all((idx>=0)&(idx<np.array([w,h])),axis=1)
    idx=np.clip(idx,0,[w-1,h-1]); ix,iy=idx.T
    distance,nearest=distance_transform_edt(~mask,return_indices=True)
    near=np.column_stack([nearest[1,iy,ix],nearest[0,iy,ix]])
    err=distance[iy,ix]*valid
    p_delta=near-xy
    world=(p_delta/np.array([w*.5,-h*.5]))@np.linalg.pinv(matrix[:2,:3]).T
    world[:,0]=0
    world[~valid]=0
    return err,world
def clip_lengths(v,amount):
    return v*np.minimum(1,amount/np.maximum(np.linalg.norm(v,axis=1),1e-12))[:,None]
def aligned_normals(original,candidate):
    old=np.asarray(original.face_normals);new=np.asarray(candidate.face_normals)
    valid=(np.asarray(original.area_faces)>1e-10)
    return float(np.mean((new[valid]*old[valid]).sum(axis=1)<.05))

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('job',type=Path);ap.add_argument('--camera-report',type=Path,required=True);ap.add_argument('--output',type=Path,required=True)
    a=ap.parse_args();a.output.mkdir(parents=True,exist_ok=False)
    source=a.job/'model-high.glb'; h=hashlib.sha256(source.read_bytes()).hexdigest()
    mesh=next(iter(trimesh.load(source,force='scene',process=False).geometry.values()))
    # GLB may split vertices because of attributes. Weld coincident vertices once;
    # use a separate exported welded control for any effect of that operation.
    mesh=trimesh.Trimesh(vertices=np.asarray(mesh.vertices).copy(),faces=np.asarray(mesh.faces).copy(),process=False)
    mesh.merge_vertices()
    mesh.visual.vertex_colors=[147,162,177,255]
    assert mesh.is_watertight, 'Only closed sources are eligible'
    mesh.export(a.output/'controle_soldado.glb',include_normals=True)
    cal=json.loads(a.camera_report.read_text())
    center=mesh.bounds.mean(axis=0)
    observed={}
    for role,items in cal['camera_candidates'].items():
        mode=cal['camera_convention'] if role in ('left','right') else 'template'
        ref=np.array(Image.open(a.job/'references'/f'{role}.png').convert('RGBA').resize((384,384),Image.Resampling.LANCZOS))[:,:,3]>127
        observed[role]=(camera(items[mode]['parameters'],center),ref)
    def render_scores(test):
        r=SurfaceRenderer(test)
        try:return {k:iou(mask,r.render(m,384)[:,:,3]>.5) for k,(m,mask) in observed.items()}
        finally:r.close()
    anchor=render_scores(mesh)
    left,lvec=vectors(mesh.vertices,*observed['left'])
    right,rvec=vectors(mesh.vertices,*observed['right'])
    trust=np.minimum(left,right)
    aidx,bidx=mesh.edges_unique.T
    neighbors=np.bincount(np.r_[aidx,bidx],minlength=len(trust))
    records={}
    for step in [.025,.045]:
        key=f'deslocamento_{int(step*1000)}mm'
        selected=trust>2.5
        field=clip_lengths((lvec+rvec)*.5,step)*selected[:,None]
        for _ in range(4):
            sum_d=np.zeros_like(field);np.add.at(sum_d,aidx,field[bidx]);np.add.at(sum_d,bidx,field[aidx])
            field=(.55*field+.45*sum_d/np.maximum(neighbors,1)[:,None])*(trust>1)[:,None]
        trial=mesh.copy();trial.vertices=np.asarray(mesh.vertices)+field
        normal_bad=aligned_normals(mesh,trial)
        scores=render_scores(trial)
        guard=(normal_bad<=.001 and trial.is_watertight and all(scores[r]>=anchor[r]-.015 for r in ('front','back')))
        records[key]={'watertight':bool(trial.is_watertight),'bad_normal_fraction':normal_bad,'kept_face_indices':bool(np.array_equal(trial.faces,mesh.faces)),
                      'fraction_moved':float((np.linalg.norm(field,axis=1)>.001).mean()),'input_iou':scores,'accepted_for_eval':bool(guard)}
        if guard:trial.export(a.output/(key+'.glb'),include_normals=True)
    assert hashlib.sha256(source.read_bytes()).hexdigest()==h
    out={'source_sha256':h,'front_back_baseline':anchor,'variants':records,'test_only':True}
    (a.output/'relatorio.json').write_text(json.dumps(out,indent=2),encoding='utf-8');print(json.dumps(out),flush=True)
if __name__=='__main__':main()

