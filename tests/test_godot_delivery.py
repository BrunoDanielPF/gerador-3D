import json,zipfile
import trimesh
from app.mesh import export_asset


def test_export_packages_automatic_godot_scene_without_changing_glb(tmp_path):
    source=trimesh.creation.box();source.visual.vertex_colors=[30,140,220,255]
    metadata=export_asset(source,tmp_path,100,2,False,settings=dict(export_mode='faithful'))
    assert metadata['godot_scene']=='model.tscn'
    assert 'path="model.glb"' in (tmp_path/'model.tscn').read_text()
    assert 'vertex_color_use_as_albedo = true' in (tmp_path/'godot_vertex_colors.gd').read_text()
    with zipfile.ZipFile(tmp_path/'godot-asset.zip') as package:
        assert package.read('model.glb')==(tmp_path/'model.glb').read_bytes()
        assert package.read('model.tscn')==(tmp_path/'model.tscn').read_bytes()
        assert package.read('godot_vertex_colors.gd')==(tmp_path/'godot_vertex_colors.gd').read_bytes()
        assert json.loads(package.read('metadata.json'))['godot_scene']=='model.tscn'
    loaded=trimesh.load(tmp_path/'model.glb',force='mesh',process=False)
    assert len(loaded.faces)==len(source.faces) and loaded.visual.kind=='vertex'
