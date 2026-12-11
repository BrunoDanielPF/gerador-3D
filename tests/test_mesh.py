import json
import zipfile

import numpy as np
import trimesh

from app.mesh import export_asset,godot_transform

def test_custom_lod_uses_final_geometry_for_collision(tmp_path):
    source=trimesh.creation.icosphere(subdivisions=2,radius=.5);source.visual.vertex_colors=[180,110,50,255]
    def builder(source,budget,level):
        mesh=trimesh.creation.box([1.1,.9,.9]);mesh.visual.vertex_colors=[180,110,50,255]
        builder.last_stats={'kind':'test constrained replacement'};return mesh
    builder.last_stats={}
    export_asset(source,tmp_path,1000,2,False,settings={'export_mode':'game'},lod_builder=builder)
    final=next(iter(trimesh.load(tmp_path/'model.glb',force='scene').geometry.values()))
    hull=next(iter(trimesh.load(tmp_path/'collision.glb',force='scene').geometry.values()))
    assert np.max(final.vertices@hull.face_normals.T-np.einsum('ij,ij->i',hull.triangles_center,hull.face_normals))<1e-5


def test_low_poly_glb_roundtrip_preserves_color_scale_and_lods(tmp_path):
    (tmp_path/"job.json").write_text('{"status":"running"}')
    (tmp_path/"source.png").write_bytes(b"internal original")
    source=trimesh.creation.icosphere(subdivisions=3)
    # Asymmetric shape catches accidental axis/scale changes.
    source.apply_scale([1,2,3])
    source.visual.vertex_colors=np.tile([220,140,55,255],(len(source.vertices),1))
    metadata=export_asset(source,tmp_path,400,2.0,True,settings={'export_mode':'game'})
    assert [lod["triangles"] for lod in metadata["lods"]] == [400,200,100]
    assert metadata["rigged"] is False and metadata["animations"] == []
    collider=next(iter(trimesh.load(tmp_path/'collision.glb',force='scene').geometry.values()))
    assert len(collider.faces)<=128
    normalized=trimesh.transform_points(source.vertices,godot_transform(source,2.0))
    normal=collider.face_normals;centers=collider.triangles_center
    assert np.max(normalized@normal.T-np.einsum('ij,ij->i',centers,normal))<1e-5
    for lod in metadata["lods"]:
        scene=trimesh.load(tmp_path/lod["file"],force="scene")
        mesh=next(iter(scene.geometry.values()))
        assert len(mesh.faces)<=lod["triangles"]
        assert mesh.visual.kind=="vertex"
        assert np.allclose(mesh.visual.vertex_colors[:,:3],[220,140,55])
        assert abs(mesh.bounds[0,1])<.05
        assert abs(mesh.extents.max()-2)<.05
        assert np.isfinite(mesh.vertices).all()
    with zipfile.ZipFile(tmp_path/"godot-asset.zip") as archive:
        assert archive.testzip() is None
        assert {"model.glb","model-lod1.glb","model-lod2.glb","collision.glb","metadata.json","GODOT.md"}<=set(archive.namelist())
        assert json.loads(archive.read("metadata.json"))["up_axis"]=="Y"
        assert "job.json" not in archive.namelist() and "source.png" not in archive.namelist()


def test_generic_reducer_validates_closed_sources_and_does_not_fill_open_sources(monkeypatch):
    from app.mesh import simplify_colored
    source=trimesh.creation.icosphere(subdivisions=3);source.visual.vertex_colors=[90,130,170,255]
    reduced=trimesh.creation.icosphere(subdivisions=2)
    damaged=trimesh.Trimesh(reduced.vertices,np.vstack([reduced.faces,[0,0,0]]),process=False)
    monkeypatch.setattr(trimesh.Trimesh,'simplify_quadric_decimation',lambda *_a,**_kw:damaged.copy())
    result=simplify_colored(source,350)
    assert result.is_watertight and len(result.faces)<=350
    assert result.metadata['reduction_validation']['after_closed']
    assert np.all(result.visual.vertex_colors[:,:3]==[90,130,170])
    opened=trimesh.Trimesh(reduced.vertices,reduced.faces[:-1],process=False)
    output=simplify_colored(opened,350)
    assert not output.is_watertight and len(output.faces)==len(opened.faces)
    assert not output.metadata['reduction_validation']['after_closed']
