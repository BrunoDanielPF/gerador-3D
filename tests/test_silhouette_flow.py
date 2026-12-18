import numpy as np
import trimesh
from PIL import Image
from app.coherent_control import known_cameras
from app.silhouette_flow import refine
from app.texturing import SurfaceRenderer


def test_region_projection_distinguishes_occlusion_and_exterior():
    from app.silhouette_flow import region_support
    positions = np.zeros((512,512,4))
    positions[256,256] = [0,0,-.2,1]
    positions[256,384] = [.5,0,0,1]
    region = np.zeros((512,512), dtype=np.uint8)
    region[256,256]=255
    vertices=np.array([[0,0,-.2],[0,0,.4],[.5,0,0],[2,0,0]])
    member,visible,outside=region_support(vertices,np.eye(4),positions,region,.01)
    assert member.tolist()==[True,True,False,False]
    assert visible.tolist()==[True,False,False,False]
    assert outside.tolist()==[False,False,True,False]


def test_independent_support_and_conflicting_direction():
    from app.silhouette_flow import agreement_weight
    a = np.array([[1.,0,0,1.]])
    b = np.array([[2.,0,0,.5]])
    opposite = np.array([[-1.,0,0,1.]])
    weak = np.array([[1.,0,0,.001]])
    assert agreement_weight([a])[0] == 0
    assert agreement_weight([a,weak])[0] == 0
    assert agreement_weight([a,b])[0] == 1
    assert agreement_weight([a,b,opposite])[0] == 0
    assert agreement_weight([opposite,b,a])[0] == 0


def test_global_framing_recovery_preserves_local_protrusion():
    from app.silhouette_flow import residual_motion
    angles = np.arange(360)*np.pi/180
    normals = np.column_stack((np.cos(angles), np.sin(angles)))
    xy = 255.5 + 140*normals
    offsets = np.array([3.,-2.]) + .02*(xy-255.5)
    offsets[:8] += normals[:8]*6
    residual, params = residual_motion(xy,normals,offsets,np.ones(360,bool))
    np.testing.assert_allclose(params[:2],[3,-2],atol=.1)
    assert abs(params[2]-.02)<.001
    projected = (residual*normals).sum(1)
    assert projected[:8].min()>5.8
    assert np.max(np.abs(projected[8:]))<.2


def test_matching_silhouette_does_not_move_vertices():
    mesh = trimesh.creation.icosphere(subdivisions=2)
    matrix = known_cameras(mesh)["front"][1]
    renderer = SurfaceRenderer(mesh, clay=True)
    try:
        mask = renderer.render(matrix, 512)[:,:,3] > .5
    finally:
        renderer.close()
    ref = Image.fromarray((mask*255).astype("uint8")).convert("RGBA")
    ref.putalpha(Image.fromarray((mask*255).astype("uint8")))
    result, stats = refine(mesh, {"front":matrix}, {"front":ref})
    np.testing.assert_array_equal(result.vertices, mesh.vertices)
    assert stats["stationary"] == len(mesh.vertices)


def test_silhouette_expansion_leaves_hidden_back_unchanged():
    mesh = trimesh.creation.icosphere(subdivisions=3)
    source = mesh.vertices.copy()
    matrix = known_cameras(mesh)["front"][1]
    renderer = SurfaceRenderer(mesh, clay=True)
    try:
        mask = renderer.render(matrix, 512)[:,:,3] > .5
    finally:
        renderer.close()
    from scipy.ndimage import binary_dilation
    ref = Image.new("RGBA",(512,512))
    ref.putalpha(Image.fromarray((binary_dilation(mask,iterations=4)*255).astype("uint8")))
    result, stats = refine(mesh, {"front":matrix}, {"front":ref})
    np.testing.assert_array_equal(source,mesh.vertices)
    np.testing.assert_array_equal(mesh.faces,result.faces)
    hidden=source[:,2]<-.7
    np.testing.assert_array_equal(result.vertices[hidden],source[hidden])
    renderer = SurfaceRenderer(result, clay=True)
    try:
        actual = renderer.render(matrix,512)[:,:,3] > .5
    finally:
        renderer.close()
    expected = np.asarray(ref.getchannel("A")) > 128
    assert (actual ^ expected).sum() < (mask ^ expected).sum()
    assert stats["flipped"]==stats["float32_invalid"]==0
