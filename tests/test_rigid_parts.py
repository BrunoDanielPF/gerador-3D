import json
import numpy as np
import pytest
import trimesh
from PIL import Image
from app.rigid_parts import recognize, partition, textured, solid, prepare


def box():
    mesh = trimesh.creation.box(extents=[2,1,1])
    mesh.visual = trimesh.visual.TextureVisuals(
        uv=np.full((len(mesh.vertices),2),.4),
        material=trimesh.visual.material.PBRMaterial(baseColorTexture=Image.new('RGB',(32,32))))
    return mesh


def test_lid_is_closed_with_pivot_on_rear_seam():
    mesh = box()
    before = mesh.vertices.copy()
    body, moving, original = partition(mesh,dict(kind='lid',level=.1))
    lid,pivot,axis,degrees = moving['Lid']
    np.testing.assert_allclose(pivot,[0,.1,-.5])
    assert axis==[1,0,0] and degrees<0
    assert body.volume()+lid.volume()==pytest.approx(mesh.volume)
    for part in (body,lid):
        obj = textured(part,mesh.visual.material,original,[.6,.7])
        assert solid(obj).volume()==pytest.approx(part.volume())
        assert np.any(np.isclose(obj.visual.uv[:,0],.6))
    np.testing.assert_array_equal(mesh.vertices,before)


def test_no_component_without_evidence():
    mesh = box()
    assert recognize(mesh,{})['kind']=='review'
    with pytest.raises(ValueError,match='confirmed'):
        partition(mesh,dict(kind='review'))


def test_one_view_does_not_authorize_a_lid():
    item = dict(box=[0,0,500,500],label='a treasure chest',score=.99)
    assert recognize(box(),dict(front=[item]))['kind']=='review'


def test_stale_detections_cannot_write_a_model(tmp_path):
    (tmp_path/'detections.json').write_text(json.dumps(dict(source='old')))
    source = tmp_path/'model.glb'
    source.write_bytes(b'new')
    with pytest.raises(ValueError,match='changed'):
        prepare(source,tmp_path)
    assert not (tmp_path/'parts.glb').exists()


def test_open_input_is_rejected():
    mesh = box()
    mesh.update_faces(np.arange(len(mesh.faces)-1))
    with pytest.raises(ValueError,match='closed'):
        solid(mesh)
