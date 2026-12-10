import numpy as np
import trimesh

from app.geometry import camera_basis,clean_fragments


def test_fragment_cleanup_retains_multiple_substantial_parts():
    body=trimesh.creation.icosphere(subdivisions=2)
    accessory=trimesh.creation.icosphere(subdivisions=1,radius=.2)
    accessory.apply_translation([2,0,0])
    noise=trimesh.creation.box(extents=[.005,.005,.005])
    noise.apply_translation([4,0,0])
    result=clean_fragments(trimesh.util.concatenate([body,accessory,noise]))
    assert len(result.faces)==len(body.faces)+len(accessory.faces)
    assert len(result.split())==2
    assert result.bounds[1,0]<3


def test_camera_basis_preserves_screen_right_and_up():
    basis=camera_basis({'position':[0,3,0],'target':[0,0,0]})
    assert np.allclose(basis@basis.T,np.eye(3))
    assert np.isclose(np.linalg.det(basis),1)
    assert np.allclose(basis@np.array([0,0,1]),[0,1,0])
    assert np.allclose(basis@np.array([-1,0,0]),[1,0,0])
