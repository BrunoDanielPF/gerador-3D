"""Cross-check local deformation on original drawings using disjoint view sets."""
from evaluate_eight_inputs import (ROOT, BASE, Image, sha, save, np, json, trimesh,
    silhouette_metrics, board, rgba_image)
from app.coherent_control import CARDINALS
from app.silhouette_flow import refine
from app.texturing import SurfaceRenderer
from scripts.benchmark_stage_quality import CASES, RESERVED


def main(known=False, compensate=False, consensus=False):
    dest = ROOT/"docs/images/eight-input"
    results = {}
    refs = {}
    images = {"base":{}, "candidate":{}}
    for case,ident in CASES.items():
        folder = ROOT/"data/models"/ident
        stage = json.loads((ROOT/"data/experiments/stage-quality-v4"/case/"report.json").read_text())
        for path,digest in stage["input_sha256"].items():
            if sha(ROOT/path)!=digest:
                raise ValueError("Source drift")
        cameras = {r:np.array(m) for r,m in stage["fixed_matrices"].items()}
        source = {r:Image.open(folder/"references"/(r+".png")).convert("RGBA") for r in cameras}
        mesh = trimesh.load(folder/"model-high.glb",force="mesh",process=False)
        if known:
            from app.master_benchmark import outward_copy
            folder = BASE/case
            controls = json.loads((BASE/"summary.json").read_text())[case]
            prior = json.loads((dest/"metrics.json").read_text())["results"][case]
            path = folder/"native-native.glb"
            if sha(path)!=prior["hashes"]["four"]:
                raise ValueError("Control drift")
            mesh,_ = outward_copy(trimesh.load(path,force="mesh",process=False))
            mesh.apply_transform(prior["four"]["placement"])
            cameras = {r:np.array(c["matrix"]) for r,c in controls["cameras"].items()}
            source = {r:Image.open(folder/"references"/(r+".png")).convert("RGBA") for r in cameras}
        results[case] = {}
        for training,reserved in ((CARDINALS,RESERVED),(RESERVED,CARDINALS)):
            candidate,stats = refine(mesh,{r:cameras[r] for r in training},source,compensate=compensate,consensus=consensus)
            item = dict(training=training,correction=stats)
            for key,m in zip(images,(mesh,candidate)):
                renderer = SurfaceRenderer(m,clay=True)
                metrics = {}
                try:
                    for role in reserved:
                        rgba = renderer.render(cameras[role],512)
                        metrics[role]=silhouette_metrics(np.asarray(source[role])[:,:,3]>128,rgba[:,:,3]>.5)
                        if role in ("front_left","back"):
                            label=case+" / "+role
                            refs[label]=source[role]
                            images[key][label]=rgba_image(rgba)
                finally:
                    renderer.close()
                item[key]=dict(views=metrics,mean=float(np.mean([v["contour_pixels"] for v in metrics.values()])))
            results[case][training[0]]=item
            print(case,training[0],item["base"]["mean"],item["candidate"]["mean"],stats["float32_invalid"],flush=True)
    name = ("guarded-residual-" if compensate else "guarded-") + ("split" if known else "drawings")
    if consensus:
        name = "grid-" + name
    board(dest/(name+".jpg"),[("reference","Referência"),("base","Mestre"),("candidate","Residual" if compensate else "Ajuste local")],tuple(refs),images,refs)
    save(dest/(name+".json"),dict(results=results,adopted=False,code=sha(ROOT/"app/silhouette_flow.py")))


if __name__=="__main__":
    import sys
    main("--known" in sys.argv, "--compensate" in sys.argv, "--consensus" in sys.argv)
