import numpy as np
import trimesh
from app.surface_orientation import orient_visible_components


def test_first_hit_orientation_corrects_inverted_surface_without_moving_it():
    mesh=trimesh.creation.icosphere(subdivisions=2);mesh.invert();vertices=mesh.vertices.copy();triangles=np.sort(mesh.faces,axis=1)
    output,report=orient_visible_components(mesh,[[0,0,5],[5,0,0],[0,0,-5],[-5,0,0]])
    assert output.volume>0 and report['reversed_faces']==len(mesh.faces)
    np.testing.assert_array_equal(output.vertices,vertices);np.testing.assert_array_equal(np.sort(output.faces,axis=1),triangles)
    assert mesh.volume<0


def test_correct_orientation_and_insufficient_evidence_are_preserved():
    mesh=trimesh.creation.icosphere(subdivisions=1)
    output,report=orient_visible_components(mesh,[[0,0,5]])
    np.testing.assert_array_equal(output.faces,mesh.faces);assert report['reversed_faces']==0
