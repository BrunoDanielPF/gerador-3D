import numpy as np
import trimesh
import pytest
from app.projective_bands import ProjectiveBands
from app.projective_selection import select_training_safe


def test_training_regression_triggers_backtracking_without_reserved_views():
    mesh=trimesh.creation.icosphere(subdivisions=2)
    matrix=np.array([[1,0,0,0],[0,1,0,0],[0,0,-1,2],[0,0,-1,4]],float)
    field=ProjectiveBands(matrix,[0,0,4],mesh.bounds)
    baseline={r:dict(valid=True,iou=.8,contour_pixels=2.) for r in ('left','back','right')}
    calls=[]
    def evaluate(candidate):
        calls.append(candidate)
        return {r:dict(valid=True,iou=.81,contour_pixels=2.2 if len(calls)==1 else 1.9) for r in baseline}
    result, _, selection=select_training_safe(mesh,field,[.1,.1,.1],evaluate,baseline)
    assert selection['selected'] and selection['coefficient_scale']==.5
    assert len(calls)==2 and not selection['reserved_views_used']
    assert not np.array_equal(mesh.vertices,result.vertices)


def test_no_training_gain_retains_control_and_rejects_extra_views():
    mesh=trimesh.creation.icosphere(subdivisions=1)
    matrix=np.array([[1,0,0,0],[0,1,0,0],[0,0,-1,2],[0,0,-1,4]],float)
    field=ProjectiveBands(matrix,[0,0,4],mesh.bounds)
    baseline={r:dict(valid=True,iou=.8,contour_pixels=2.) for r in ('left','back','right')}
    result, geometry, selection=select_training_safe(mesh,field,[.1,.1,.1],lambda _:baseline,baseline)
    assert not selection['selected'] and geometry is None
    np.testing.assert_array_equal(result.vertices,mesh.vertices)
    with pytest.raises(ValueError):
        select_training_safe(mesh,field,[.1,.1,.1],lambda _:baseline,{**baseline,'front_left':baseline['left']})
