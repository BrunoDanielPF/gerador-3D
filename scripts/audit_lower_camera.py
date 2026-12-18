"""Can a camera correction inferred below the head predict its silhouette?"""
import json
import sys
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image
from scipy.optimize import minimize

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from app.texturing import SurfaceRenderer
from app.stage_quality import silhouette_metrics
from app.region_bundle import load_bundle_case
from scripts.benchmark_stage_quality import CASES, ROLES, board, rgba_image
from scripts.experiment_projective_bands import sha,save


def correction(matrix,center,p):
    yaw,pitch,scale,x,y=p
    axis=matrix[0,:3]/np.linalg.norm(matrix[0,:3])
    rotation=trimesh.transformations.rotation_matrix(np.radians(pitch),axis,center)
    rotation=rotation@trimesh.transformations.rotation_matrix(np.radians(yaw),[0,1,0],center)
    m=matrix@rotation
    m[:2]=m[:2]*scale+np.array([[x],[-y]])*m[3]/256
    return m


def fit(renderer, matrix, center, lower):
    def loss(p):
        mask=renderer.render(correction(matrix,center,p),256)[:,:,3]>.5
        pred=mask[-len(lower):]
        return 1-(pred&lower).sum()/max(1,(pred|lower).sum())
    initial=[0.,0.,1.,0.,0.]
    result=minimize(loss,initial,method="Powell",bounds=[(-6,6),(-5,5),(.94,1.06),(-12,12),(-12,12)],
                    options=dict(maxfev=240,ftol=.0001,xtol=.0005))
    best=result.x if result.fun<loss(initial) else np.array(initial)
    return correction(matrix,center,best),best.tolist()


def main():
    dest=ROOT/"docs/images/eight-input"
    results={}
    images={"base":{}, "fit":{}}
    refs={}
    for case,ident in CASES.items():
        stage_path=ROOT/"data/experiments/stage-quality-v4"/case/"report.json"
        stage=json.loads(stage_path.read_text())
        if any(sha(ROOT/path)!=digest for path,digest in stage["input_sha256"].items()):
            raise ValueError("Input drift")
        folder=ROOT/"data/models"/ident
        mesh=trimesh.load(folder/"model-high.glb",force="mesh",process=False)
        masks={} if case=="chest" else load_bundle_case(ROOT/"data/experiments/head-bundles-v1",case,ident,ROOT)[0]
        proxy=SurfaceRenderer(mesh.simplify_quadric_decimation(face_count=16000),clay=True)
        full=SurfaceRenderer(mesh,clay=True)
        results[case]={}
        try:
            for role in ROLES:
                if case!="chest" and role not in masks:
                    continue
                ref=Image.open(folder/"references"/(role+".png")).convert("RGBA")
                expected=np.array(ref.getchannel("A"))>128
                if case=="chest":
                    ys=np.where(expected)[0]
                    split=int((ys.min()+ys.max())/2)
                    window=np.s_[:split,:]
                else:
                    y,x=np.nonzero(masks[role]>128)
                    split=int(y.max()+13)
                    window=np.s_[max(0,y.min()-12):split,max(0,x.min()-12):x.max()+13]
                start=(split+13)//2
                lower=np.array(ref.getchannel("A").resize((256,256),Image.Resampling.NEAREST))[start:]>128
                if lower.sum()<100:
                    raise ValueError("Insufficient evidence")
                matrix=np.array(stage["fixed_matrices"][role])
                fitted,params=fit(proxy,matrix,mesh.bounds.mean(0),lower)
                row=dict(params=params,split=split,training_start=2*start)
                for key,m in zip(images,(matrix,fitted)):
                    rgba=full.render(m,512)
                    predicted=rgba[:,:,3]>.5
                    row[key]={region:silhouette_metrics(expected[sl],predicted[sl]) for region,sl in
                              [('upper',window),('lower',np.s_[2*start:,:]),('whole',np.s_[:,:])]}
                    if role in ("front_left","right"):
                        label=case+" / "+role
                        refs[label]=ref
                        images[key][label]=rgba_image(rgba)
                results[case][role]=row
        finally:
            full.close()
            proxy.close()
        print(case,len(results[case]),flush=True)
    board(dest/"lower-fit.jpg",[("reference","Referência"),("base","Câmera anterior"),("fit","Ajuste inferior")],tuple(refs),images,refs)
    save(dest/"lower-fit.json",dict(results=results,adopted=False,code=sha(Path(__file__))))


if __name__=="__main__":
    main()
