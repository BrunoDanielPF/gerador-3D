from study_region_shape import RUN,ROOT,CASES,OUT,json,trimesh,refine
from app.turnaround import export_turnaround
from app.frontal_field import frontal_field
from app.rigid_parts import digest
from PIL import Image
import shutil

directory=RUN.parent/'visibility-v1'
directory.mkdir(exist_ok=True)
for name in ['chest','robot','fisher']:
    root=ROOT/'data/models'/('e3a7decb-2526-479e-93f1-937e3db4870e' if name=='robot' else CASES[name])
    prior=RUN.parent/'paint-detail-v1/production/fisher/single-v2'
    ref=root/'references'
    obs=RUN.parent/'face-parts-v1/robot.json' if name=='robot' else OUT/name/'observations.json'
    views=json.loads(obs.read_text())['views']
    original=root/'model-high.glb'
    sha=digest(original)
    mesh=trimesh.load(original,force='mesh',process=False)
    updated,stats=refine(mesh,ref,views)
    print(name,stats,flush=True)
    if name!='fisher':
        assert updated is mesh and frontal_field(mesh,Image.open(ref/'front.png'),views) is None
        continue
    assert stats['applied']
    dest=directory/'stable'
    dest.mkdir(exist_ok=False)
    shutil.copyfile(obs,dest/'observations.json')
    settings=json.loads((prior/'metadata.json').read_text())['settings']
    settings['regional_head']=True
    meta=export_turnaround(updated,ref,dest,settings,dict(regional_head=stats),original=mesh)
    assert meta['frontal_owner_applied'] and digest(original)==sha
    print([lod.get('portrait_depth') for lod in meta['lods']],flush=True)
