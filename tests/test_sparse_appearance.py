import numpy as np
import pytest
from app.sparse_appearance import SparseAppearance,native_to_gltf,gltf_to_native,read_native_post


def test_trilinear_linear_field_and_axis_round_trip():
    coords=np.array(np.meshgrid([1,2],[1,2],[1,2],indexing='ij')).reshape(3,-1).T;points=(coords+.5)/8-.5;values=np.c_[points+1,points+2];field=SparseAppearance(coords,values,8);query=np.array([[-.25,-.25,-.25],[-.23,-.27,-.28]])
    actual,coverage=field.sample(query);np.testing.assert_allclose(actual,np.c_[query+1,query+2]);assert coverage['interpolated'].all()
    np.testing.assert_allclose(gltf_to_native(native_to_gltf(query)),query)


def test_missing_neighbors_renormalize_without_inventing_distant_paint():
    field=SparseAppearance([[1,1,1]],[[.8,.2,.1,0,.5,1]],8);values,coverage=field.sample([[-.25,-.25,-.25],[.4,.4,.4]])
    np.testing.assert_allclose(values[0],[.8,.2,.1,0,.5,1]);assert coverage['valid'].tolist()==[True,False]
    _,coverage=field.sample([[.4,.4,.4]],max_nearest_voxels=1);assert not coverage['valid'][0]
    with pytest.raises(ValueError):SparseAppearance([[1,1,1],[1,1,1]],np.ones((2,6)),8)


def test_native_payload_preserves_surface_and_rejects_truncated_field(tmp_path):
    points=np.array([[0,0,0],[.1,0,0],[0,.1,0]],dtype='<f4');faces=np.array([[0,1,2]],dtype='<i4');coords=np.array([[256,256,256]],dtype='<i4');values=np.array([[.7,.4,.2,0,.8,1]],dtype='<f4');path=tmp_path/'raw.post'
    payload=np.array([3,1,1,512],dtype='<i4').tobytes()+b''.join(x.tobytes() for x in (points,faces,coords,values));path.write_bytes(payload)
    mesh,field=read_native_post(path);np.testing.assert_array_equal(mesh.vertices,points);np.testing.assert_array_equal(mesh.faces,faces);np.testing.assert_array_equal(field.values,values)
    path.write_bytes(payload[:-4])
    with pytest.raises(ValueError,match='payload size'):read_native_post(path)
