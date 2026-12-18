"""Evaluate four and eight inputs on independent known-camera renders."""
import json
from benchmark_eight_inputs import BASE, OUT, ROOT, sha, save, Image
import numpy as np
import trimesh
from scipy.ndimage import binary_erosion
from app.coherent_control import CARDINALS, fit_cardinal_frame
from app.master_benchmark import outward_copy
from app.stage_quality import silhouette_metrics
from app.texturing import SurfaceRenderer, pose_matrix
from scripts.benchmark_stage_quality import board, rgba_image


def render(mesh, matrices):
    renderer = SurfaceRenderer(mesh, clay=True)
    try:
        return {k: (renderer.render(m,512), renderer.render(m,512,positions=True))
                for k,m in matrices.items()}
    finally:
        renderer.close()


def main():
    protocol = json.loads((OUT / "protocol.json").read_text())
    records = json.loads((BASE / "summary.json").read_text())
    current = ROOT / "app/coherent_control.py"
    if protocol["status"] != "completed":
        raise ValueError("Incomplete or changed run")
    if protocol["code"] != sha(current):
        snapshot = ROOT / "docs/experimentos/sources/eight-input-v1.py.txt"
        def generation_code(path):
            return path.read_text(encoding="utf-8").split("def fit_cardinal_frame")[0]
        if sha(snapshot) != protocol["code"] or generation_code(current) != generation_code(snapshot):
            raise ValueError("Generation code drift")
    images = {"four":{}, "eight":{}}
    refs = {}
    results = {}
    for case, run in protocol["results"].items():
        record = records[case]
        folder = BASE / case
        old = record["variants"]["native"]
        paths = {"source": folder/"source.glb", "four": folder/"native-native.glb", "eight": OUT/(case+".glb")}
        hashes = {k:sha(p) for k,p in paths.items()}
        if hashes != dict(source=record["source_asset_sha256"],four=old["native_sha256"],eight=run["mesh"]):
            raise ValueError("Mesh drift")
        target = trimesh.load(paths["source"],force="mesh",process=False)
        cameras = {r:(c["camera"],np.array(c["matrix"])) for r,c in record["cameras"].items()}
        matrices = {}
        for role,(cam,_) in cameras.items():
            center = np.array(cam["target"])
            rotation = trimesh.transformations.rotation_matrix(np.pi/8,[0,1,0])[:3,:3]
            eye = center + rotation @ (np.array(cam["position"])-center)
            matrices[role] = pose_matrix(eye,center,(0,1,0),cam["fov"])
        truth = render(target, matrices)
        result = dict(hashes=hashes)
        for key in images:
            mesh,_ = outward_copy(trimesh.load(paths[key],force="mesh",process=False))
            if key == "four":
                placement = old["placement"]
            else:
                masks = {r:Image.open(folder/"references"/(r+".png")).convert("RGBA") for r in CARDINALS}
                _,placement = fit_cardinal_frame(mesh,target,cameras,masks)
            matrix = next(c["matrix"] for c in placement["candidates"] if c["yaw"]==0)
            mesh.apply_transform(matrix)
            views = render(mesh, matrices)
            metrics = {}
            for role,(rgba,pos) in views.items():
                ref,gt = truth[role]
                metrics[role] = silhouette_metrics(ref[:,:,3]>.5,rgba[:,:,3]>.5)
                if role=="front":
                    refs[case]=rgba_image(ref)
                    images[key][case]=rgba_image(rgba)
            result[key]=dict(views=metrics, placement=matrix, closed=bool(mesh.is_watertight),
                             contour=float(np.mean([m["contour_pixels"] for m in metrics.values()])))
            if key=="four":
                first=views
        distances=[[],[]]
        for role,(_,gt) in truth.items():
            a,b=first[role][1],views[role][1]
            mask=binary_erosion((gt[:,:,3]>.5)&(a[:,:,3]>.5)&(b[:,:,3]>.5),iterations=2)
            if mask.sum()<40:
                raise ValueError("Insufficient overlap")
            for idx,p in enumerate((a,b)):
                distances[idx].append(float(np.linalg.norm(p[mask,:3]-gt[mask,:3],axis=1).mean()/target.extents.max()))
        for key,d in zip(images,distances):
            result[key]["relative_position"]=float(np.mean(d))
        results[case]=result
        print(case,[(result[k]["contour"],result[k]["relative_position"]) for k in images],flush=True)
    dest=ROOT/"docs/images/eight-input"
    dest.mkdir(exist_ok=True)
    board(dest/"comparison.jpg",[("reference","Origem 3D"),("four","4 imagens"),("eight","8 imagens")],tuple(refs),images,refs)
    save(dest/"metrics.json",dict(protocol=protocol,results=results,adopted=False,angle_offset=22.5))


if __name__=="__main__":
    main()
