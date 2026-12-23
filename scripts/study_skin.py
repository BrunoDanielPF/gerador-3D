from study_articulation import ROOT, OUT, CASES
from app.rig_skin import animate
from app.rigid_parts import digest
import json,shutil

project=OUT/'godot'
project.mkdir(exist_ok=True)
expected={}
for name in CASES:
    plan=json.loads((OUT/name/'plan.json').read_text())
    for level in range(3):
        folder=OUT/name/str(level)
        result=json.loads((folder/'report.json').read_text())
        assert result['accepted'] and result['sha256']==digest(folder/'parts.glb')
        assert all(p['pivot']==plan['pivots'][k] for k,p in result['parts'].items())
        key=name+str(level)
        animate(folder/'parts.glb',project/(key+'.glb'),result['parts'])
        expected[key]=plan['pivots']
(project/'expected.json').write_text(json.dumps(expected))
(project/'project.godot').write_text('config_version=5\n[application]\nconfig/name="Rig test"\n')
shutil.copyfile(ROOT/'scripts/check_skin.gd',project/'check.gd')
