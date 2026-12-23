from study_articulation import ROOT, OUT, CASES
from app.rigid_parts import prepare
import json
for name in ('chest','fisher','cat','capy'):
    folder = OUT/name
    plan = json.loads((folder/'plan.json').read_text())
    for index,file in enumerate(['model.glb','model-lod1.glb','model-lod2.glb']):
        directory = folder/str(index)
        directory.mkdir(exist_ok=True)
        if (directory/'parts.glb').exists():
            continue
        path = ROOT/'data/experiments/paired-levels-v1'/name/'preserve'/file
        try:
            result = prepare(path,directory,plan=plan)
            (directory/'report.json').write_text(json.dumps(result,indent=2))
            print(name,index,result['accepted'],result.get('reason'),flush=True)
        except ValueError as exc:
            print(name,index,exc,flush=True)
