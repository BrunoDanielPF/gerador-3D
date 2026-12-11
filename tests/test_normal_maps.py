import json
import struct
import numpy as np
import trimesh
import pytest
from PIL import Image
from app.normal_maps import DetailNormalSampler,bake_normal_map,tangent_mesh,export_normal_glb


def plane(slope=(0,0),height=0):
    vertices=np.array([[-.5,-.5,0],[.5,-.5,0],[.5,.5,0],[-.5,.5,0]],float)
    vertices[:,2]=vertices[:,:2]@np.asarray(slope)+height
    mesh=trimesh.Trimesh(vertices,[[0,1,2],[0,2,3]],process=False)
    mesh.visual=trimesh.visual.TextureVisuals(uv=[[0,0],[1,0],[1,1],[0,1]],material=trimesh.visual.material.PBRMaterial(baseColorTexture=Image.new('RGB',(2,2),'white')))
    return mesh


def test_transfer_uses_exported_uv_orientation_and_explicit_tangents(tmp_path):
    low=plane();high=plane((.2,.3))
    mesh,image,stats=bake_normal_map(high,low,64,max_distance_fraction=.5)
    encoded=np.asarray(image)[32,32]/255*2-1
    tangent=mesh.vertex_attributes['_TANGENT'][0]
    normal=mesh.vertex_normals[0];bitangent=np.cross(normal,tangent[:3])*tangent[3]
    recovered=encoded[0]*tangent[:3]+encoded[1]*bitangent+encoded[2]*normal
    assert np.dot(recovered/np.linalg.norm(recovered),high.face_normals[0])>.999
    assert encoded[0]<-.1 and encoded[1]>.2
    assert stats['matched_fraction']>.95
    mesh.visual.material.normalTexture=image
    path=tmp_path/'normal.glb';export_normal_glb(mesh,path)
    raw=path.read_bytes();length=struct.unpack_from('<I',raw,12)[0];tree=json.loads(raw[20:20+length])
    attributes=tree['meshes'][0]['primitives'][0]['attributes']
    assert 'TANGENT' in attributes and '_TANGENT' not in attributes
    assert 'normalTexture' in tree['materials'][0]


def test_transfer_rejects_far_and_back_facing_surfaces():
    points=np.array([[0,0,0.]])
    normals=np.array([[0,0,1.]])
    for high in (plane(height=2),plane(height=.01)):
        if high.bounds[0,2]<1:high.invert()
        result,matched=DetailNormalSampler(high,.1).sample(points,normals)
        assert not matched.any()
        np.testing.assert_array_equal(result,normals)


def test_synthetic_parts_keep_neutral_normal_map():
    low=plane();low.vertex_attributes['_PART_ID']=np.ones(4)
    _,image,stats=bake_normal_map(plane((.2,.3)),low,32,max_distance_fraction=.5)
    assert stats['eligible_texels']==0 and stats['excluded_part_texels']>500
    assert np.all(np.asarray(image)==[128,128,255])


def test_collapsed_uv_faces_get_distinct_free_patches_without_geometry_changes():
    from app.normal_maps import repair_uv_triangles
    mesh=plane();uv=mesh.visual.uv.copy();uv[:,1]=0
    mapping,faces,uv,count=repair_uv_triangles(mesh,np.arange(4),mesh.faces,uv,64)
    assert count==2
    np.testing.assert_array_equal(mesh.vertices[mapping][faces],mesh.triangles)
    assert not set(faces[0])&set(faces[1])
    repaired=trimesh.Trimesh(mesh.vertices[mapping],faces,process=False)
    repaired.visual=trimesh.visual.TextureVisuals(uv=uv,material=mesh.visual.material)
    assert np.isfinite(tangent_mesh(repaired).vertex_attributes['_TANGENT']).all()


def test_inverted_smooth_corner_is_repaired_without_moving_vertices():
    low=plane();normals=low.vertex_normals.copy();normals[0]*=-1;low.vertex_normals=normals
    result=tangent_mesh(low)
    np.testing.assert_array_equal(result.triangles,low.triangles)
    assert result.metadata['normal_frame_repaired_faces']==2
    assert np.all(np.ptp(result.vertex_attributes['_TANGENT'][:,3].reshape(-1,3),axis=1)==0)


def test_mirrored_uv_preserves_normal_direction():
    low=plane();low.visual.uv[:,0]=1-low.visual.uv[:,0]
    mesh,image,_=bake_normal_map(plane((.2,.3)),low,32,max_distance_fraction=.5)
    encoded=np.asarray(image)[16,16]/255*2-1
    tangent=mesh.vertex_attributes['_TANGENT'][0];n=mesh.vertex_normals[0]
    recovered=encoded[0]*tangent[:3]+encoded[1]*np.cross(n,tangent[:3])*tangent[3]+encoded[2]*n
    assert np.dot(recovered/np.linalg.norm(recovered),plane((.2,.3)).face_normals[0])>.999


def test_normal_mapped_preview_uses_detail_without_changing_silhouette():
    from app.texturing import SurfaceRenderer,pose_matrix
    mesh,image,_=bake_normal_map(plane((.2,.3)),plane(),32,max_distance_fraction=.5)
    mesh.visual.material.normalTexture=image
    matrix=pose_matrix([0,-1,3],[0,0,0])
    images=[]
    for mapped in (False,True):
        renderer=SurfaceRenderer(mesh,clay=True,normal_mapped=mapped)
        try:images.append(renderer.render(matrix,64))
        finally:renderer.close()
    np.testing.assert_array_equal(images[0][:,:,3],images[1][:,:,3])
    assert np.max(np.abs(images[0][:,:,:3]-images[1][:,:,:3]))>.03


@pytest.mark.parametrize('options',[
    dict(normal_maps=True),dict(engine='hunyuan-mv',normal_maps=True,flat=True),
    dict(engine='hunyuan-mv',normal_maps=True,appearance='vertex'),
    dict(wheel_paint=True),dict(engine='hunyuan-mv',wheel_paint=True),
])
def test_api_rejects_incompatible_detail_settings(options):
    from pydantic import ValidationError
    from app.models3d import Reconstruction
    with pytest.raises(ValidationError):Reconstruction(asset_id='test',**options)


def test_baker_exports_rotated_tangents_and_normal_maps_in_every_lod(tmp_path):
    import zipfile
    from app.texturing import TextureBaker,SurfaceRenderer,camera_matrices
    from app.mesh import export_asset
    source=trimesh.creation.icosphere(subdivisions=2)
    source.visual.vertex_colors=[60,100,180,255]
    matrix,eye,target=camera_matrices([0,0,4,0,0],[0,0,0])
    renderer=SurfaceRenderer(source)
    try:reference=Image.fromarray(np.uint8(np.clip(renderer.render(matrix,64),0,1)*255))
    finally:renderer.close()
    camera=dict(position=eye.tolist(),target=target.tolist(),fov=40,projection_enabled=True)
    def colors(points):
        colors.last_diagnostics={'probe':np.tile([.8,.1,.2],(len(points),1))}
        return np.tile([.3,.5,.7],(len(points),1))
    baker=TextureBaker(source,reference,colors,256,0,calibration=(camera,matrix))
    baker.normal_maps=True
    metadata=export_asset(source,tmp_path,100,2,False,settings={'export_mode':'game'},appearance=baker)
    diagnostic=next(iter(trimesh.load(tmp_path/metadata['lods'][0]['diagnostic_models']['probe'],force='scene',process=False).geometry.values()))
    assert diagnostic.visual.kind=='texture' and len(diagnostic.visual.uv)==len(diagnostic.vertices)
    for lod in metadata['lods']:
        raw=(tmp_path/lod['file']).read_bytes();length=struct.unpack_from('<I',raw,12)[0];tree=json.loads(raw[20:20+length])
        assert 'normalTexture' in tree['materials'][0]
        attrs=tree['meshes'][0]['primitives'][0]['attributes']
        assert 'TANGENT' in attrs and lod['normal_map']['matched_fraction']>.5
        start=28+length
        def accessor(name):
            a=tree['accessors'][attrs[name]];view=tree['bufferViews'][a['bufferView']]
            width=4 if name=='TANGENT' else 3
            return np.frombuffer(raw,dtype='<f4',count=a['count']*width,offset=start+view.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,width)
        assert np.max(np.abs(np.sum(accessor('TANGENT')[:,:3]*accessor('NORMAL'),axis=1)))<1e-5
    with zipfile.ZipFile(tmp_path/'godot-asset.zip') as archive:
        assert {'model-normal.png','model-lod1-normal.png','model-lod2-normal.png'}<=set(archive.namelist())
    baseline=next(iter(trimesh.load(tmp_path/'diagnostics/normal-transfer/baseline.glb',force='scene',process=False).geometry.values()))
    main=next(iter(trimesh.load(tmp_path/'model.glb',force='scene',process=False).geometry.values()))
    np.testing.assert_allclose(baseline.vertex_normals,main.vertex_normals,atol=1e-6)
    np.testing.assert_array_equal(baseline.vertices,main.vertices)
    assert baseline.visual.material.normalTexture is None
