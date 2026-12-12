import numpy as np
import pytest
import trimesh
from app.head_placement import fit_head_placement
from app.texturing import SurfaceRenderer,pose_matrix


def test_cardinal_fit_recovers_shared_placement_without_reading_oblique_inputs():
    target=trimesh.creation.icosphere(subdivisions=2,radius=.5);matrices={r:pose_matrix(eye,[0,0,0],up_axis=(0,1,0)) for r,eye in {'front':[0,0,3],'left':[3,0,0]}.items()};renderer=SurfaceRenderer(target,clay=True)
    try:masks={r:np.uint8(renderer.render(m,512)[:,:,3]>.5)*255 for r,m in matrices.items()}
    finally:renderer.close()
    moved=target.copy();moved.apply_translation([.09,.05,.1]);masks['front_left']=object();matrices['front_left']=object()
    fitted,stats=fit_head_placement(moved,matrices,masks,max_evaluations=500)
    assert stats['loss_after']<stats['loss_before']*.5 and stats['training_roles']==['front','left']
    assert np.linalg.norm(fitted.bounds.mean(0))<.045
    np.testing.assert_array_equal(fitted.faces,target.faces)
    with pytest.raises(ValueError):fit_head_placement(moved,{'front':matrices['front']},{'front':masks['front']})
