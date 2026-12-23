from study_region_shape import ROOT,CASES,OUT,RUN,trimesh,json,refine
from app.turnaround import export_turnaround
from app.semantic_generation import dense_plan
from app.models3d import Reconstruction
from app.rigid_parts import digest
from app.coherent_control import known_cameras
from compare_painted_levels import passes,rgba_image
import shutil,numpy as np

import sys
RUN=RUN.parent/('face-parts-v1' if '--parts' in sys.argv else 'muzzle-v1')
for name in ['capy','cat','fisher','chest']:
    if '--cat-only' in sys.argv and name!='cat':
        continue
    src=ROOT/'data/models'/CASES[name]
    d=RUN/name/('balanced' if name=='capy' else 'product')
    d.mkdir(parents=True,exist_ok=False)
    obs=OUT/name/'observations.json'
    shutil.copyfile(obs,d/'observations.json')
    mesh=trimesh.load(src/'model-high.glb',force='mesh',process=False)
    before=digest(src/'model-high.glb')
    adjusted,stats=refine(mesh,src/'references',json.loads(obs.read_text())['views'])
    (d/'shape.json').write_text(json.dumps(stats))
    print(name,stats.get('muzzle',stats.get('reason')),flush=True)
    if name=='fisher' and stats.get('portrait'):
        # The portrait study exports this character independently.
        continue
    if name not in ('capy','cat'):
        from app.frontal_field import frontal_field
        from PIL import Image
        assert adjusted is mesh
        assert frontal_field(mesh,Image.open(src/'references/front.png'),json.loads(obs.read_text())['views']) is None
        continue
    plan=dense_plan(adjusted,src/'references',d,2.)
    settings=Reconstruction(asset_id=CASES[name],engine='hunyuan-mv',export_mode='game',triangles=12000,coherent_parts=False,preserve_topology=True,full_lod_texture=True,frontal_owner=True,regional_head=True,wheel_atlas=True,animated_parts=True).model_dump()
    meta=export_turnaround(adjusted,src/'references',d,settings,dict(regional_head=stats,wheel_plan=plan))
    assert before==digest(src/'model-high.glb') and meta['wheel_atlas_applied']
    for lod in meta['lods']:
        path=d/lod['file']
        new=trimesh.load(path,force='mesh',process=False)
        if not stats['applied']:
            old=trimesh.load(ROOT/'data/experiments/paint-detail-v1/production'/name/'single-v2'/lod['file'],force='mesh',process=False)
            np.testing.assert_array_equal(old.triangles,new.triangles)
        if path.name=='model.glb':
            for r,(img,_) in passes(new,known_cameras(mesh)).items():
                rgba_image(img).save(d/(r+'.png'))
    print(name,stats.get('gain'),plan['kind'],flush=True)
