from study_paint_detail import ROOT,RUN,CASES,passes,known_cameras,trimesh,rgba_image,np,json
from app.models3d import Reconstruction
from app.turnaround import export_turnaround
from app.rigid_parts import digest
import shutil,zipfile

for name in ['capy','cat','fisher','chest']:
    src=ROOT/'data/models'/CASES[name]
    master=trimesh.load(src/'model-high.glb',force='mesh',process=False)
    base=dict(asset_id=CASES[name],engine='hunyuan-mv',export_mode='game',triangles=12000,coherent_parts=False,preserve_topology=True,full_lod_texture=True)
    for variant in ['control','single-v2']:
        d=RUN/'production'/name/variant
        if (d/'result.json').exists():
            continue
        d.mkdir(parents=True,exist_ok=False)
        shutil.copyfile(ROOT/'data/experiments/articulation-v1'/name/'observations.json',d/'observations.json')
        settings=Reconstruction(**base,frontal_owner=variant!='control').model_dump()
        result=export_turnaround(master,src/'references',d,settings,{})
        row=dict(applied=result['frontal_owner_applied'],levels=[])
        for lod in result['lods']:
            path=d/lod['file']
            mesh=trimesh.load(path,force='mesh',process=False)
            assert mesh.visual.material.baseColorTexture.size==(1024,1024)
            row['levels'].append(dict(sha=digest(path),triangles=len(mesh.faces)))
            if variant!='control':
                old=trimesh.load(d.parent/'control'/lod['file'],force='mesh',process=False)
                np.testing.assert_array_equal(mesh.triangles,old.triangles)
                if not row['applied']:
                    np.testing.assert_array_equal(np.asarray(mesh.visual.material.baseColorTexture),np.asarray(old.visual.material.baseColorTexture))
            if path.name=='model.glb':
                for r,(img,_) in passes(mesh,known_cameras(master)).items():
                    rgba_image(img).save(d/(r+'.png'))
        with zipfile.ZipFile(d/'godot-asset.zip') as z:
            assert z.testzip() is None
        (d/'result.json').write_text(json.dumps(row))
        print(name,variant,row['applied'],flush=True)
