import numpy as np
from PIL import Image
import trimesh
from app.master_atlas import MasterAtlasSampler


class Fallback:
    def sample_surface(self,points,normals):return np.tile([1.,0.,1.],(len(points),1))


def test_atlas_transfer_respects_uv_orientation_distance_and_facing():
    mesh=trimesh.Trimesh(vertices=[[0,0,0],[1,0,0],[0,1,0]],faces=[[0,1,2]],process=False)
    pixels=np.zeros((8,8,3),np.uint8);pixels[:4]=[255,0,0];pixels[4:]=[0,0,255]
    mesh.visual=trimesh.visual.TextureVisuals(uv=[[0,0],[1,0],[0,1]],material=trimesh.visual.material.PBRMaterial(baseColorTexture=Image.fromarray(pixels)))
    sampler=MasterAtlasSampler(mesh,Fallback(),.02)
    points=np.array([[.1,.75,.001],[.1,.1,.001],[.1,.1,.1],[.2,.2,.001]])
    normals=np.array([[0,0,1],[0,0,1],[0,0,1],[0,0,-1]])
    colors=sampler.sample_surface(points,normals)
    np.testing.assert_allclose(colors[0],[1,0,0],atol=.01)
    np.testing.assert_allclose(colors[1],[0,0,1],atol=.01)
    np.testing.assert_array_equal(colors[2:],[[1,0,1],[1,0,1]])
    assert sampler.last_report['transferred_fraction']==.5


def test_sampling_at_texel_center_returns_exact_stored_color():
    mesh=trimesh.Trimesh(vertices=[[0,0,0],[1,0,0],[0,1,0]],faces=[[0,1,2]],process=False)
    pixels=np.zeros((8,8,3),np.uint8)
    pixels[6,1]=255
    material=trimesh.visual.material.PBRMaterial(baseColorTexture=Image.fromarray(pixels))
    mesh.visual=trimesh.visual.TextureVisuals(uv=[[0,0],[1,0],[0,1]],material=material)
    sampler=MasterAtlasSampler(mesh,Fallback(),.02)
    color=sampler.sample_surface([[1.5/8,1.5/8,.001]],[[0.,0.,1.]])
    np.testing.assert_allclose(color,1.,atol=1e-5)
