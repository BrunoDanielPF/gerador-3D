import json,zipfile
import numpy as np
import pytest
import trimesh
from app.mesh import export_asset,godot_transform
from app.model_job_state import read_verified_export
from app.models3d import Reconstruction


def test_default_export_preserves_all_faces_and_disconnected_components_without_reducer(tmp_path,monkeypatch):
    from app import mesh as module
    body=trimesh.creation.icosphere(subdivisions=3);detail=trimesh.creation.box([.1,.1,.1]);detail.apply_translation([0,0,1.4])
    source=trimesh.util.concatenate([body,detail]);source.visual.vertex_colors=[120,180,80,255]
    original_vertices=source.vertices.copy();original_faces=source.faces.copy()
    def forbidden(*a,**kw):raise AssertionError('Dense export cannot invoke a reducer.')
    monkeypatch.setattr(module,'simplify_colored',forbidden)
    # An old optimized artifact must not leak into the new dense package.
    (tmp_path/'model-lod1.glb').write_bytes(b'stale');(tmp_path/'model-lod1-normal.png').write_bytes(b'stale')
    meta=export_asset(source,tmp_path,100,2,False)
    result=trimesh.load(tmp_path/'model.glb',force='mesh',process=False)
    assert len(result.faces)==len(source.faces)>100 and len(meta['lods'])==1
    assert len(result.split(only_watertight=False))==2
    assert np.allclose(result.vertices,trimesh.transform_points(source.vertices,godot_transform(source,2)),atol=1e-6)
    assert np.array_equal(source.vertices,original_vertices) and np.array_equal(source.faces,original_faces)
    assert meta['export_mode']=='faithful' and not meta['mesh_reduction_applied'] and meta['triangle_budget'] is None
    assert read_verified_export(tmp_path)['source_triangles']==len(source.faces)
    with zipfile.ZipFile(tmp_path/'godot-asset.zip') as archive:
        assert 'model-high.glb' in archive.namelist()
        assert 'model-lod1.glb' not in archive.namelist() and 'model-lod1-normal.png' not in archive.namelist()


def test_painting_cannot_silently_replace_dense_geometry(tmp_path):
    source=trimesh.creation.icosphere(subdivisions=2)
    class IncorrectPainter:
        def __call__(self,*args):return trimesh.creation.box()
    with pytest.raises(ValueError,match='contagem de faces'):export_asset(source,tmp_path,100,2,False,appearance=IncorrectPainter())


def test_dense_package_rejects_metadata_claiming_reduced_source(tmp_path):
    source=trimesh.creation.icosphere(subdivisions=2);export_asset(source,tmp_path,100,2,False)
    path=tmp_path/'metadata.json';meta=json.loads(path.read_text(encoding='utf-8'));meta['source_triangles']+=1
    path.write_text(json.dumps(meta),encoding='utf-8')
    with pytest.raises(ValueError,match='triangle count'):read_verified_export(tmp_path)


def test_api_defaults_to_dense_detail_and_requires_explicit_geometry_optimization():
    request=Reconstruction(asset_id='test')
    assert request.export_mode=='faithful' and request.resolution==256 and not request.flat
    for option in ('flat','regular_wheels','preserve_thin_parts'):
        with pytest.raises(ValueError):Reconstruction(asset_id='test',engine='hunyuan-mv',**{option:True})
        assert Reconstruction(asset_id='test',engine='hunyuan-mv',export_mode='game',**{option:True}).export_mode=='game'
    with pytest.raises(ValueError):export_asset(trimesh.creation.box(),None,100,2,True)


def test_actual_uv_baker_preserves_dense_faces_and_exports_texture(tmp_path):
    from PIL import Image
    from app.texturing import TextureBaker,camera_matrices
    source=trimesh.creation.icosphere(subdivisions=2);source.visual.vertex_colors=[80,120,180,255]
    matrix,eye,target=camera_matrices([0,0,4,0,0],[0,0,0])
    camera=dict(position=eye.tolist(),target=target.tolist(),fov=40,projection_enabled=True)
    reference=Image.new('RGBA',(64,64),(80,120,180,255))
    baker=TextureBaker(source,reference,lambda points:np.tile([.3,.5,.7],(len(points),1)),256,0,calibration=(camera,matrix))
    meta=export_asset(source,tmp_path,100,2,False,appearance=baker)
    result=trimesh.load(tmp_path/'model.glb',force='mesh',process=False)
    assert len(result.faces)==len(source.faces)>100 and result.visual.kind=='texture'
    assert result.visual.material.baseColorTexture is not None and len(meta['lods'])==1
    assert read_verified_export(tmp_path)['export_mode']=='faithful'
