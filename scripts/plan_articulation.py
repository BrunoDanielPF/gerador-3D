from study_articulation import ROOT, OUT, CASES
from app.semantic_generation import initial_parts
import json,trimesh,traceback

for name,ident in CASES.items():
    source = ROOT/'data/models'/ident
    folder = OUT/name
    mesh = trimesh.load(source/'model-high.glb',force='mesh',process=False)
    try:
        plan = initial_parts(mesh,source/'references',json.loads((folder/'observations.json').read_text()))
        print(name,plan['kind'],plan.get('pivots'),flush=True)
        (folder/'plan.json').write_text(json.dumps(plan,indent=2))
    except ValueError:
        traceback.print_exc()
