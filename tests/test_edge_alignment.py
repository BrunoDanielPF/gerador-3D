import numpy as np
import pytest
from app.edge_alignment import InteriorEdgeEvidence


def reference():
    image=np.ones((96,96,4));image[:8,:,3]=0;image[-8:,:,3]=0
    image[:,:8,3]=0;image[:,-8:,3]=0;image[:,46:50,:3]=0
    return image


def normals(split):
    image=np.zeros((96,96,4));image[8:88,8:88,3]=1
    image[:,:split,0]=1;image[:,split:,1]=1
    return image


def test_internal_geometry_boundary_prefers_matching_observed_line():
    evidence=InteriorEdgeEvidence(reference())
    aligned,count=evidence.score(normals(48));shifted,_=evidence.score(normals(65))
    assert count>8 and aligned<shifted*.2


def test_empty_or_only_alpha_edges_do_not_create_perfect_evidence():
    image=reference();image[:,:,:3]=.6
    evidence=InteriorEdgeEvidence(image)
    assert not evidence.available
    assert evidence.score(normals(48))[0]>.05
    evidence=InteriorEdgeEvidence(reference());flat=normals(48);flat[:,:,:3]=[0,0,1]
    assert evidence.score(flat)[0]>.05


def test_invalid_edge_weight_is_rejected_before_rendering():
    from app.texturing import fit_reference_camera
    for value in (-1,float('nan'),float('inf')):
        with pytest.raises(ValueError,match='Edge weight'):fit_reference_camera(None,None,edge_weight=value)
