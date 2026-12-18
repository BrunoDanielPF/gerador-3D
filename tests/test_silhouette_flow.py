import numpy as np
import trimesh
from PIL import Image
from app.coherent_control import known_cameras
from app.silhouette_flow import refine
from app.texturing import SurfaceRenderer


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
