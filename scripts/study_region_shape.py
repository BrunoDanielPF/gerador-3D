from study_articulation import ROOT,OUT,CASES
from app.region_shape import refine
from app.rigid_parts import digest
import trimesh,json
RUN=ROOT/'data/experiments/region-shape-v1'
if __name__=='__main__':
    for name,ident in CASES.items():
        src=ROOT/'data/models'/ident
        mesh=trimesh.load(src/'model-high.glb',force='mesh',process=False)
        views=json.loads((OUT/name/'observations.json').read_text())['views']
        result,report=refine(mesh,src/'references',views)
        report['source']=digest(src/'model-high.glb')
        dest=RUN/name
        dest.mkdir(parents=True,exist_ok=True)
        (dest/'shape.json').write_text(json.dumps(report,indent=2))
        print(name,str(report.get('gain')),report.get('reason'),report['applied'],flush=True)
        if report['applied']:
            result.export(dest/'regional.glb')
