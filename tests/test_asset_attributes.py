import numpy as np
import trimesh
from app.asset_attributes import load_paint_mesh,replace_base_color_texture,without_normal_map
from app.normal_maps import export_normal_glb


def test_paint_roundtrip_preserves_custom_parts_authored_normals_and_tangents(tmp_path):
    a=trimesh.creation.box();b=a.copy();b.apply_translation([2,0,0]);mesh=trimesh.util.concatenate([a,b])
    mesh.visual.vertex_colors=[100,120,130,255];ids=np.r_[np.zeros(len(a.vertices)),np.full(len(b.vertices),7)].astype('float32')[:,None]
    mesh.vertex_attributes['_PART_ID']=ids;tangent=np.tile([1,0,0,1],(len(mesh.vertices),1)).astype('float32');mesh.vertex_attributes['_TANGENT']=tangent
    export_normal_glb(mesh,tmp_path/'source.glb');loaded=load_paint_mesh(tmp_path/'source.glb')
    np.testing.assert_array_equal(loaded.vertex_attributes['_PART_ID'],ids);np.testing.assert_array_equal(loaded.vertex_attributes['_TANGENT'],tangent)
    np.testing.assert_allclose(loaded.vertex_normals,mesh.vertex_normals,atol=1e-7)
    export_normal_glb(loaded,tmp_path/'candidate.glb');again=load_paint_mesh(tmp_path/'candidate.glb')
    np.testing.assert_array_equal(again.vertex_attributes['_PART_ID'],ids);np.testing.assert_array_equal(again.vertices,loaded.vertices)


def test_texture_only_edit_keeps_original_attribute_buffers_and_normal_image(tmp_path):
    import json,struct,pytest
    from PIL import Image
    mesh=trimesh.creation.box();mesh.visual=trimesh.visual.TextureVisuals(uv=np.zeros((len(mesh.vertices),2)),material=trimesh.visual.material.PBRMaterial(baseColorTexture=Image.new('RGB',(8,8),'blue'),normalTexture=Image.new('RGB',(8,8),(128,128,255))))
    mesh.vertex_attributes['_PART_ID']=np.full((len(mesh.vertices),1),4,dtype='float32');mesh.vertex_attributes['_TANGENT']=np.tile([1,0,0,1],(len(mesh.vertices),1)).astype('float32')
    source=tmp_path/'source.glb';destination=tmp_path/'candidate.glb';export_normal_glb(mesh,source);original=source.read_bytes()
    replace_base_color_texture(source,destination,Image.new('RGB',(8,8),'red'))
    a=load_paint_mesh(source);b=load_paint_mesh(destination)
    for key in ['_PART_ID','_TANGENT']:np.testing.assert_array_equal(a.vertex_attributes[key],b.vertex_attributes[key])
    np.testing.assert_array_equal(a.vertices,b.vertices);np.testing.assert_array_equal(a.vertex_normals,b.vertex_normals)
    np.testing.assert_array_equal(np.asarray(a.visual.material.normalTexture),np.asarray(b.visual.material.normalTexture));assert source.read_bytes()==original
    def decode(raw):
        length=struct.unpack_from('<I',raw,12)[0];return json.loads(raw[20:20+length]),raw[28+length:]
    before,buffer=decode(original);after,new_buffer=decode(destination.read_bytes());assert new_buffer.startswith(buffer)
    for key in ['meshes','nodes','accessors','materials']:assert before[key]==after[key]
    baseline=tmp_path/'normal-control.glb';without_normal_map(destination,baseline);control=load_paint_mesh(baseline)
    assert control.visual.material.normalTexture is None
    np.testing.assert_array_equal(np.asarray(control.visual.material.baseColorTexture),np.asarray(b.visual.material.baseColorTexture))
    assert decode(baseline.read_bytes())[1]==new_buffer
    with pytest.raises(ValueError,match='source'):replace_base_color_texture(source,source,Image.new('RGB',(8,8)))
