import json
import numpy as np
import pytest
from app.models3d import Reconstruction
from app.semantic_generation import observed_features, deliver
from app.rigid_parts import digest,prepare
from app.rig_skin import animate
import trimesh
from PIL import Image
from pygltflib import GLTF2


def test_features_count_cameras_and_reject_occluded_face():
    def item(label):
        return dict(label=label,score=.6)
    obs={'views':{'front':[item('eye'),item('leg'),item('hand'),item('hand')],
                  'left':[item('leg')],'back':[item('eye')]}}
    assert observed_features(obs,'head')=={'leg':['front','left']}
    assert not observed_features(obs,'lid')


@pytest.mark.parametrize('conflict',[dict(engine='triposr'),dict(flat=True),dict(regular_wheels=True),
                                      dict(normal_maps=True),dict(export_mode='faithful')])
def test_motion_requires_compatible_input(conflict):
    base=dict(asset_id='a',engine='hunyuan-mv',export_mode='game',animated_parts=True)
    assert Reconstruction(**base).animated_parts
    with pytest.raises(ValueError):
        Reconstruction(**(base|conflict))


def test_hollow_body_and_clip(tmp_path):
    obj=trimesh.creation.box([2,1,1])
    obj.visual=trimesh.visual.TextureVisuals(uv=np.full((len(obj.vertices),2),.5),
        material=trimesh.visual.material.PBRMaterial(baseColorTexture=Image.new('RGB',(32,32),'brown')))
    path=tmp_path/'model.glb'
    obj.export(path)
    before=digest(path)
    plan=dict(kind='lid',level=.1,pivots={'Lid':[0,.1,-.5]},cavity=[1.2,.3,.6])
    result=prepare(path,tmp_path,plan=plan)
    assert result['accepted'] and result['removed_interior_volume']==pytest.approx(.216)
    assert result['relative_volume_error']<1e-5 and digest(path)==before
    from app.motion_delivery import build_proxies,write_scene
    from app.mesh import package_asset
    proxies=build_proxies(tmp_path/'parts.glb',plan)
    assert len(proxies['shapes']['Body'])==5
    assert len(proxies['shapes']['Lid'])==1
    write_scene(tmp_path,'motion-0.glb',proxies)
    package_asset(tmp_path)
    from zipfile import ZipFile
    with ZipFile(tmp_path/'godot-asset.zip') as archive:
        assert {'motion-0.tscn','motion_body.gd'}<=set(archive.namelist())
    outfile=tmp_path/'animated.glb'
    animate(tmp_path/'parts.glb',outfile,result['parts'])
    output=GLTF2.load(str(outfile))
    assert [output.nodes[j].name for j in output.skins[0].joints]==['BoneBody','BoneLid']
    assert output.animations[0].channels[0].target.node==output.skins[0].joints[1]
    assert all(m.primitives[0].attributes.WEIGHTS_0 is not None for m in output.meshes)
    with pytest.raises(ValueError,match='breaches'):
        prepare(path,tmp_path,plan=plan|dict(cavity=[3,.4,.7]))
    assert digest(path)==before


def test_failed_level_does_not_publish_partial_rig(tmp_path,monkeypatch):
    from app import rigid_parts,rig_skin
    def fake(path,folder,plan):
        return dict(accepted=folder.name=='0',reason='inconsistent',parts={})
    monkeypatch.setattr(rigid_parts,'prepare',fake)
    from app import motion_delivery
    monkeypatch.setattr(motion_delivery,'build_proxies',lambda *args:dict(shapes={}))
    monkeypatch.setattr(rig_skin,'animate',lambda path,out,parts,rig:out.write_bytes(b'test'))
    meta={'lods':[dict(file='model.glb'),dict(file='model-lod1.glb')]}
    result=deliver(tmp_path,meta,dict(kind='head'))
    assert not result['accepted'] and result['level']==1
    assert not list(tmp_path.glob('motion-*.glb'))
