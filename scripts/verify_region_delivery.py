"""Verify motion on the production textured assets, without touching their static ZIPs."""
from study_region_shape import ROOT,RUN,CASES,trimesh,json
from app.semantic_generation import dense_plan,deliver
from app.mesh import package_asset
import zipfile,shutil,sys
muzzle='--muzzle' in sys.argv
if muzzle:
    RUN=RUN.parent/('face-parts-v1' if '--parts' in sys.argv else 'muzzle-v1')
baseline=RUN
portrait='--portrait' in sys.argv
if portrait:
    RUN=RUN.parent/'visibility-v1'
if '--zones' in sys.argv:
    RUN=RUN.parent/'head-zones-v1'
if '--materials' in sys.argv:
    RUN=RUN.parent/'materials-v1'
if '--surface' in sys.argv:
    RUN=RUN.parent/'surface-v1'
project=RUN/'game'
project.mkdir(exist_ok=True)
expected={}
for name,ident in CASES.items():
    src=ROOT/'data/models'/ident
    prior=baseline/name/'product' if name in ('cat','capy') else RUN.parent/'paint-detail-v1'/'production'/name/'single-v2'
    if muzzle and name=='capy':
        prior=baseline/name/'balanced'
    if portrait and name=='fisher':
        prior=RUN/'stable'
    if '--zones' in sys.argv:
        prior=RUN/name/'product'
    folder=RUN/'packaged'/name
    folder.mkdir(parents=True,exist_ok=True)
    metadata=json.loads((prior/'metadata.json').read_text())
    for row in metadata['lods']:
        shutil.copyfile(prior/row['file'],folder/row['file'])
    shutil.copyfile(prior/'observations.json',folder/'observations.json')
    if muzzle:
        source=prior/'model-high.glb' if name in ('cat','capy') or (portrait and name=='fisher') else src/'model-high.glb'
    else:
        adjusted=json.loads((RUN/name/'shape.json').read_text())['applied']
        source=RUN/name/'regional.glb' if adjusted else src/'model-high.glb'
    master=trimesh.load(source,force='mesh',process=False)
    plan=dense_plan(master,src/'references',folder,2.)
    (folder/'plan.json').write_text(json.dumps(plan))
    result=deliver(folder,metadata,plan)
    print(name,result['accepted'],result.get('reason'),flush=True)
    if not result['accepted']:
        raise RuntimeError(result.get('reason',name))
    metadata['motion']=result
    (folder/'metadata.json').write_text(json.dumps(metadata))
    package_asset(folder)
    with zipfile.ZipFile(folder/'godot-asset.zip') as archive:
        assert archive.testzip() is None
        for level,row in enumerate(result['levels']):
            key=name+str(level)
            scene=archive.read(row['scene']).decode().replace(row['file'],key+'.glb')
            (project/(key+'.tscn')).write_text(scene)
            (project/(key+'.glb')).write_bytes(archive.read(row['file']))
            (project/'motion_body.gd').write_bytes(archive.read('motion_body.gd'))
            expected[key]=dict(shapes={k:[0]*(5 if k=='Body' and name=='chest' else 1) for k in row['colliders']})
(project/'expected.json').write_text(json.dumps(expected))
shutil.copyfile(ROOT/'data/experiments/proxies-v1/project.godot',project/'project.godot')
