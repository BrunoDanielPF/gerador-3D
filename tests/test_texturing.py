import numpy as np
import trimesh
from PIL import Image

from app.texturing import SurfaceRenderer,TextureBaker,camera_matrices
from app.mesh import export_asset

def test_multiple_renderers_do_not_mix_gl_contexts():
    red=trimesh.creation.box();red.visual.vertex_colors=[255,0,0,255]
    blue=trimesh.creation.box();blue.visual.vertex_colors=[0,0,255,255]
    a=SurfaceRenderer(red);b=SurfaceRenderer(blue)
    matrix,_,_=camera_matrices([0,0,3,0,0],[0,0,0])
    try:
        ra=a.render(matrix,64);rb=b.render(matrix,64);again=a.render(matrix,64)
        assert np.allclose(ra[32,32,:3],[1,0,0])
        assert np.allclose(rb[32,32,:3],[0,0,1])
        assert np.allclose(again,ra)
    finally:a.close();b.close()


def test_projection_rejects_backfaces_and_occluded_surfaces():
    mesh=trimesh.creation.box()
    mesh.visual.vertex_colors=[180,80,30,255]
    renderer=SurfaceRenderer(mesh)
    matrix,eye,target=camera_matrices([0,0,3,0,0],[0,0,0])
    try:
        reference=renderer.render(matrix,128)
        surface=renderer.render(matrix,512,positions=True)
    finally:renderer.close()
    baker=TextureBaker.__new__(TextureBaker)
    baker.source=mesh;baker.reference=reference;baker.visible_surface=surface
    baker.matrix=matrix;baker.projection_strength=1
    baker.camera={'position':eye.tolist(),'projection_enabled':True}
    points=np.array([[.5,0,0],[-.5,0,0],[-.5,0,0]])
    normals=np.array([[1,0,0],[-1,0,0],[1,0,0]])
    colors,weights=baker.project(points,normals)
    assert weights[0]>.9
    assert weights[1]==0 and weights[2]==0
    assert np.isfinite(colors).all()
    clay=SurfaceRenderer(mesh,clay=True)
    try:rendered=clay.render(matrix,128)
    finally:clay.close()
    assert np.isfinite(rendered).all()
    assert (rendered[:,:,3]>.5).sum()>100


def test_uv_texture_roundtrip_and_finite_normal_raster(tmp_path):
    mesh=trimesh.creation.icosphere(subdivisions=2)
    mesh.visual.vertex_colors=[30,70,180,255]
    renderer=SurfaceRenderer(mesh)
    matrix,_,_=camera_matrices([0,0,3.8,0,0],[0,0,0])
    try:reference=renderer.render(matrix,128)
    finally:renderer.close()
    ref=Image.fromarray(np.uint8(np.clip(reference,0,1)*255))
    baker=TextureBaker(mesh,ref,lambda points:np.tile([.1,.25,.7],(len(points),1)),512,.95)
    metadata=export_asset(mesh,tmp_path,200,2,False,settings={'export_mode':'game'},appearance=baker)
    assert baker.camera['silhouette_iou']>.75
    assert [lod['resolution'] for lod in metadata['lods']]==[512,256,256]
    for lod in metadata['lods']:
        scene=trimesh.load(tmp_path/lod['file'],force='scene')
        result=next(iter(scene.geometry.values()))
        assert result.visual.kind=='texture'
        assert result.visual.material.baseColorTexture.size==(lod['resolution'],lod['resolution'])
        assert np.isfinite(result.vertices).all()
        assert np.asarray(result.visual.material.baseColorTexture).max()>50
        assert len(result.faces)<=200


def test_normal_pass_preserves_signed_world_normals_and_matches_surface_positions():
    from app.texturing import pose_matrix
    mesh=trimesh.Trimesh([[-.5,-.5,-.5],[.5,-.5,-.5],[.5,-.5,.5],[-.5,-.5,.5]],[[0,1,2],[0,2,3]],process=False);renderer=SurfaceRenderer(mesh,normal_pass=True)
    matrix=pose_matrix([0,-3,0],[0,0,0])
    try:
        normals=renderer.render(matrix,64);positions=renderer.render(matrix,64,positions=True)
    finally:renderer.close()
    assert np.allclose(normals[32,32,:3],[0,-1,0])
    assert normals[32,32,1]<-.9 and positions[32,32,3]>.5
    assert abs(positions[32,32,1]+.5)<1e-6
