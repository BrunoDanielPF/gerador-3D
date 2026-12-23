import numpy as np
import pytest
import trimesh
from PIL import Image
from app.biped import biped,weights
from app.frontal_field import frontal_field
from app.models3d import Reconstruction


def test_semantic_guard_protects_nonvehicles():
    mesh=trimesh.creation.icosphere()
    assert frontal_field(mesh,Image.new('RGBA',(512,512)),{}) is None
    assert biped(mesh,1.,dict(arm=['front','left'])) is None


def test_bilateral_weights_are_normalized_and_continuous_across_uv_seams():
    rig=dict(center=0.,height=2.,low=0.,shoulder=.45)
    names=['Body','Head']+[key+s for s in ('R','L') for key in ('Arm','Elbow','Thigh','Knee')]
    points=np.array([[.75,1.25,.1],[-.75,1.25,.1],[.3,.2,.1],[-.3,.2,.1],[0,1.6,.1],[0,1.6,.1]])
    ids,w=weights(points,rig,names)
    assert [names[i] for i in ids[:,0]]==['ElbowL','ElbowR','KneeL','KneeR','Body','Body']
    np.testing.assert_allclose(w.sum(axis=1),1.)
    assert w.min()>=0 and w.max()<=1
    np.testing.assert_array_equal(ids[-1],ids[-2])


def test_options_preserve_defaults_and_do_not_override_geometry():
    base=dict(asset_id='model',engine='hunyuan-mv')
    assert not Reconstruction(**base).frontal_owner
    with pytest.raises(ValueError):
        Reconstruction(**base,full_lod_texture=True)
    assert Reconstruction(**base,export_mode='game',full_lod_texture=True,frontal_owner=True).triangles==3000
    with pytest.raises(ValueError):
        Reconstruction(asset_id='x',engine='triposr',frontal_owner=True)
