"""Fit a shared correction across two regions, audit independent point annotations."""
from pathlib import Path
from audit_lower_camera import (ROOT, CASES, Image, np, trimesh, json, minimize,
    SurfaceRenderer, silhouette_metrics, correction, sha, save, board, rgba_image)


def allowed(before, after):
    return all(after[k]["valid"] and after[k]["contour_pixels"] <= before[k]["contour_pixels"]
               and after[k]["iou"] >= before[k]["iou"] for k in before)


def fit(proxy, matrix, center, expected, windows):
    target = expected[1::2,1::2]
    crops = [tuple(slice((v.start or 0)//2, (v.stop or 512)//2) for v in window)
             for window in windows.values()]
    def errors(p):
        mask = proxy.render(correction(matrix,center,p),256)[:,:,3]>.5
        return np.array([1-(target[s]&mask[s]).sum()/max(1,(target[s]|mask[s]).sum()) for s in crops])
    initial = np.array([0.,0.,1.,0.,0.])
    base = errors(initial)
    def objective(p):
        delta = (errors(p)-base)/np.maximum(base,.02)
        return delta.mean()+max(0.,delta.max())*2
    result = minimize(objective,initial,method="Powell",bounds=[(-6,6),(-5,5),(.94,1.06),(-12,12),(-12,12)],
                      options=dict(maxfev=240,ftol=.0001,xtol=.0005))
    return result.x if result.fun<0 else initial


def facial(renderer, cameras, annotations, extent):
    front = renderer.render(cameras["front"],512,positions=True)
    result = {}
    for r in ("front_left","front_right"):
        m = cameras[r]
        pos = renderer.render(m,512,positions=True)
        for key,xy in annotations[r]["points"].items():
            if key not in annotations["front"]["points"]:
                continue
            x,y = annotations["front"]["points"][key]
            p = front[y,x]
            if p[3]<.5:
                result[r+"/"+key]=None
                continue
            clip=m@np.r_[p[:3],1.]
            uv=(clip[:2]/clip[3]*[1,-1]+1)*256-.5
            u,v=np.rint(uv).astype(int)
            visible=bool(0<=u<512 and 0<=v<512 and pos[v,u,3]>.5 and
                         np.linalg.norm(pos[v,u,:3]-p[:3])<extent*.008)
            result[r+"/"+key]=dict(error=float(np.linalg.norm(uv-xy)),visible=visible)
    return result


def main():
    dest=ROOT/"docs/images/eight-input"
    prior=json.loads((dest/"lower-fit.json").read_text())["results"]
    annotations=json.loads((ROOT/"docs/annotations/head-landmarks-v1.json").read_text())["cases"]
    images={"base":{},"selected":{}}
    refs={}
    results={}
    for case,ident in CASES.items():
        from app.region_bundle import load_bundle_case
        masks={} if case=="chest" else load_bundle_case(ROOT/"data/experiments/head-bundles-v1",case,ident,ROOT)[0]
        folder=ROOT/"data/models"/ident
        stage=json.loads((ROOT/"data/experiments/stage-quality-v4"/case/"report.json").read_text())
        if any(sha(ROOT/p)!=d for p,d in stage["input_sha256"].items()):
            raise ValueError("Source drift")
        mesh=trimesh.load(folder/"model-high.glb",force="mesh",process=False)
        proxy=SurfaceRenderer(mesh.simplify_quadric_decimation(face_count=16000),clay=True)
        full=SurfaceRenderer(mesh,clay=True)
        original={r:np.asarray(m) for r,m in stage["fixed_matrices"].items()}
        selected=original.copy()
        rows={}
        try:
            for role,old in prior[case].items():
                ref=Image.open(folder/"references"/(role+".png")).convert("RGBA")
                expected=np.array(ref.getchannel("A"))>128
                upper=np.s_[:old["split"],:]
                if role in masks:
                    y,x=np.nonzero(masks[role]>128)
                    upper=np.s_[max(0,y.min()-12):old["split"],max(0,x.min()-12):x.max()+13]
                windows=dict(upper=upper,lower=np.s_[old["training_start"]:,:],whole=np.s_[:,:])
                m=original[role]
                p=fit(proxy,m,mesh.bounds.mean(0),expected,windows)
                row=dict(params=p.tolist(),base=old["base"])
                candidate=correction(m,mesh.bounds.mean(0),p)
                pred=full.render(candidate,512)[:,:,3]>.5
                scores={k:silhouette_metrics(expected[s],pred[s]) for k,s in windows.items()}
                use=allowed(row["base"],scores) and scores["whole"]["contour_pixels"]<row["base"]["whole"]["contour_pixels"]-.05
                if use:
                    selected[role]=candidate
                row.update(proposal=scores,used=use)
                rows[role]=row
                if role in ("front_left","right"):
                    label=case+" / "+role
                    refs[label]=ref
                    for k,cam in zip(images,(m,selected[role])):
                        images[k][label]=rgba_image(full.render(cam,512))
            results[case]=dict(rows=rows)
            if annotations[case]["views"]:
                views=annotations[case]["views"]
                for r,v in views.items():
                    if sha(folder/"references"/(r+".png"))!=v["reference_sha256"]:
                        raise ValueError("Point input drift")
                results[case]["points"]={k:facial(full,c,views,mesh.extents.max()) for k,c in zip(images,(original,selected))}
        finally:
            full.close()
            proxy.close()
        print(case,sum(t["used"] for t in rows.values()),len(rows),flush=True)
    board(dest/"balanced.jpg",[("reference","Referência"),("base","Anterior"),("selected","Com proteção")],tuple(refs),images,refs)
    save(dest/"balanced.json",dict(results=results,adopted=False,code=sha(Path(__file__)),baseline=sha(dest/"lower-fit.json")))


if __name__=="__main__":
    main()
