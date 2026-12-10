import numpy as np
from app.component_tracks import pair_component_tracks
from app.texturing import pose_matrix
from app.head_projection import project_pixels


def fixture():
    views={r:dict(matrix=pose_matrix(eye,[0,0,0]),position=eye,scale=512) for r,eye in [('back',[0,4,0]),('left',[3,3,0]),('right',[-3,3,0])]}
    points=[[-.3,0,-.5],[.3,0,-.5]];boxes={}
    for r,v in views.items():
        pixels=project_pixels(points,v['matrix']);boxes[r]=[np.r_[p-[8,8],p+[8,8]].tolist() for p in pixels]
    return views,boxes


def test_component_pair_uses_reserved_view_only_for_validation():
    views,boxes=fixture();a=pair_component_tracks(views,boxes,('back','left'),'right',[[-1,-1,-1],[1,1,1]])
    assert a['accepted'] and a['max_heldout_pixels']<1e-5
    boxes['right'][0]=[v+40 for v in boxes['right'][0]]
    b=pair_component_tracks(views,boxes,('back','left'),'right',[[-1,-1,-1],[1,1,1]])
    assert not b['accepted']
    np.testing.assert_allclose([t['point'] for t in a['tracks']],[t['point'] for t in b['tracks']])


def test_missing_components_abstain():
    views,boxes=fixture();boxes['right']=boxes['right'][:1]
    assert not pair_component_tracks(views,boxes,('back','left'),'right',[[-1,-1,-1],[1,1,1]])['accepted']
