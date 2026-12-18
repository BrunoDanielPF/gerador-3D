"""Use all eight silhouettes for placement only, retaining the four-input master."""
from evaluate_eight_inputs import (ROOT, BASE, Image, fit_cardinal_frame, render,
    sha, save, np, json, trimesh, pose_matrix, silhouette_metrics, board, rgba_image,
    outward_copy, binary_erosion)
from app.coherent_control import ANGLES


def main():
    dest = ROOT / "docs/images/eight-input"
    controls = json.loads((BASE/"summary.json").read_text())
    previous = json.loads((dest/"metrics.json").read_text())
    results = {}
    images = {"four": {}, "fit": {}}
    refs = {}
    for case, data in previous["results"].items():
        record = controls[case]
        folder = BASE / case
        paths = {"source": folder/"source.glb", "four": folder/"native-native.glb"}
        if any(sha(p) != data["hashes"][k] for k,p in paths.items()):
            raise ValueError("Control drift")
        target = trimesh.load(paths["source"], force="mesh", process=False)
        mesh,_ = outward_copy(trimesh.load(paths["four"], force="mesh", process=False))
        cameras = {r:(c["camera"],np.array(c["matrix"])) for r,c in record["cameras"].items()}
        masks = {}
        for r in ANGLES:
            p = folder/"references"/(r+".png")
            if sha(p) != record["reference_sha256"][r]:
                raise ValueError("Reference drift")
            masks[r] = Image.open(p).convert("RGBA")
        _,fit = fit_cardinal_frame(mesh,target,cameras,masks,training_roles=tuple(ANGLES))
        aligned = mesh.copy()
        aligned.apply_transform(next(c["matrix"] for c in fit["candidates"] if c["yaw"]==0))
        mesh.apply_transform(data["four"]["placement"])
        matrices = {}
        for role,(cam,_) in cameras.items():
            center = np.array(cam["target"])
            rotation = trimesh.transformations.rotation_matrix(np.pi/8,[0,1,0])[:3,:3]
            eye = center + rotation @ (np.array(cam["position"])-center)
            matrices[role] = pose_matrix(eye,center,(0,1,0),cam["fov"])
        truth = render(target, matrices)
        a,b = render(mesh, matrices),render(aligned, matrices)
        result = {"placement":fit, "views":{}}
        for role,(ref,gt) in truth.items():
            mask = binary_erosion((gt[:,:,3]>.5)&(a[role][1][:,:,3]>.5)&(b[role][1][:,:,3]>.5),iterations=2)
            if mask.sum()<40:
                raise ValueError("Insufficient overlap")
            row = {}
            for key,(rgba,pos) in zip(images,(a[role],b[role])):
                row[key] = silhouette_metrics(ref[:,:,3]>.5,rgba[:,:,3]>.5)
                row[key]["position"] = float(np.linalg.norm(pos[mask,:3]-gt[mask,:3],axis=1).mean()/target.extents.max())
                if role=="front":
                    refs[case]=rgba_image(ref)
                    images[key][case]=rgba_image(rgba)
            result["views"][role]=row
        for key in images:
            result[key]={m:float(np.mean([v[key][m] for v in result["views"].values()])) for m in ("contour_pixels","position")}
        if abs(result["four"]["contour_pixels"]-data["four"]["contour"])>1e-6:
            raise ValueError("Baseline drift")
        results[case]=result
        print(case,result["four"],result["fit"],flush=True)
    board(dest/"placement.jpg",[("reference","Origem"),("four","4 silhuetas"),("fit","8 silhuetas")],tuple(refs),images,refs)
    save(dest/"placement.json",dict(results=results,offset=22.5,adopted=False))


if __name__=="__main__":
    main()
