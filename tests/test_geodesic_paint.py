import numpy as np
import trimesh
from app.geodesic_paint import complete


def surface():
    # A UV seam, a nearby disconnected sheet and a remote triangle for scale.
    return trimesh.Trimesh([[0,0,0],[1,0,0],[0,1,0],
                            [0,1,0],[1,0,0],[1,1,0],
                            [0,0,.001],[1,0,.001],[0,1,.001],
                            [20,1,0],[21,1,0],[21,2,0]],
                           np.arange(12).reshape(-1,3),process=False)


def test_propagation_crosses_uv_seam_only():
    mesh=surface()
    colors=np.eye(3)
    out,mask=complete(mesh,[0,1,2],[True,False,False],colors)
    np.testing.assert_array_equal(mask,[False,True,False])
    np.testing.assert_array_equal(out,colors[[0,0,2]])
    assert not complete(mesh,[0,1,2],[True,False,False],colors,radius=.001)[1].any()


def test_part_barrier_and_empty_source():
    mesh=surface()
    mesh.vertex_attributes['_PART_ID']=np.repeat([1,2,2,3],3)
    for flags in ([True,False,False],[False,False,False]):
        out,mask=complete(mesh,[0,1,2],flags,np.eye(3))
        assert not mask.any()
        np.testing.assert_array_equal(out,np.eye(3))


def test_guard_requires_recovery_on_withheld_faces():
    mesh=trimesh.Trimesh([[0,0,0],[1,0,0],[0,1,0],[1,1,0],[2,0,0],
                          [20,1,0],[21,1,0],[21,2,0]],
                         [[0,1,2],[2,1,3],[3,1,4],[5,6,7]],process=False)
    colors=np.array([[1.,0,0],[1.,0,0],[0.,0,0]])
    out,mask=complete(mesh,[0,1,2],[True,True,False],colors,radius=.04,validate=True)
    assert mask.tolist()==[False,False,True]
    np.testing.assert_array_equal(out[2],colors[1])
    colors[0]=[0,0,1]
    out,mask=complete(mesh,[0,1,2],[True,True,False],colors,radius=.04,validate=True)
    assert not mask.any()
    np.testing.assert_array_equal(out,colors)
