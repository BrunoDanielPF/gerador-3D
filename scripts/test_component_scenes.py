from study_articulation import OUT,ROOT,CASES
from app.semantic_generation import dense_plan
from app.motion_delivery import build_proxies,write_scene
from app.rig_skin import animate
import json,trimesh,shutil
dest=ROOT/'data/experiments/proxies-v1'
dest.mkdir(exist_ok=True)
for file in ['project.godot']:
    shutil.copyfile(OUT/'godot'/file,dest/file)
expected={}
for name,ident in CASES.items():
    src=ROOT/'data/models'/ident
    master=trimesh.load(src/'model-high.glb',force='mesh',process=False)
    plan=dense_plan(master,src/'references',OUT/name,2.)
    for level in range(3):
        folder=OUT/name/str(level)
        static=folder/'parts.glb'
        parts=json.loads((folder/'report.json').read_text())['parts']
        assert all(parts[k]['pivot']==v for k,v in plan['pivots'].items())
        target=name+str(level)+'.glb'
        animate(static,dest/target,parts,plan.get('rig'))
        shapes=build_proxies(static,plan)
        write_scene(dest,target,shapes)
        expected[name+str(level)]=shapes
        print(name,level,list(shapes['shapes']),flush=True)
(dest/'expected.json').write_text(json.dumps(expected))
