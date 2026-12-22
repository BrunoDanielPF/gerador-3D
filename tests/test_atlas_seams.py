import numpy as np
from app.atlas_seams import choose_sources


def test_both_axes_and_disconnected_islands():
    pos=np.zeros((3,3,4))
    pos[...,3]=1
    normals=np.tile([0,0,1.],(9,1))
    colors=np.tile([[0.,0.,0.],[1.,1.,1.]],(9,1,1))
    weights=np.tile([1.,0.],(9,1))
    weights[4]=[.95,1.]
    labels,stats=choose_sources(pos,normals,colors,weights,1)
    assert stats['before']['strong']==4
    assert stats['after']['strong']==0
    assert labels.tolist()==[0]*9
    pos[1,1,0]=.5
    assert choose_sources(pos,normals,colors,weights,1)[0][4]==1
    pos[1,1,0]=0
    normals[4]*=-1
    assert choose_sources(pos,normals,colors,weights,1)[0][4]==1


def test_never_select_unobserved_or_weak_alternative():
    pos=np.ones((3,3,4))
    normals=np.tile([0,0,1.],(9,1))
    colors=np.tile([[0.,0.,0.],[1.,1.,1.]],(9,1,1))
    weights=np.tile([1.,0.],(9,1))
    weights[4]=[.1,1.]
    weights[0]=0
    labels,stats=choose_sources(pos,normals,colors,weights,1)
    assert stats['changed']==0 and labels[4]==1
