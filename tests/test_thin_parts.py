import numpy as np
import pytest
import trimesh
from app.thin_parts import ThicknessReducer
from app.solid_lod import closed_body_lod


def fixture():
    body=trimesh.creation.box([1,.6,.6])
    rod=trimesh.creation.cylinder(radius=.008,height=1,sections=32);rod.apply_translation([.8,0,0])
    return trimesh.util.concatenate([body,rod]),len(body.vertices)


def test_thin_regions_get_more_weight_without_part_names_and_are_scale_invariant():
    source,split=fixture();first=ThicknessReducer(source)
    assert np.median(first.weights[split:])>np.median(first.weights[:split])*5
    assert first.report['valid_ray_fraction']>.95
    scaled=source.copy();scaled.apply_scale(13)
    np.testing.assert_allclose(ThicknessReducer(scaled).weights,first.weights,rtol=.02,atol=.02)


def test_weighted_lod_keeps_budget_components_and_export_precision_closure():
    source,_=fixture();reducer=ThicknessReducer(source)
    result,report=closed_body_lod(source,100,reducer=reducer)
    assert len(result.faces)<=100 and result.is_watertight and result.is_winding_consistent
    assert len(result.split())==2
    assert report['detail_protection']['weighted'] is True
    assert result.bounds[1,0]>.8


def test_open_surface_and_incompatible_engine_are_rejected():
    source=trimesh.creation.box();source.update_faces(np.arange(len(source.faces)-1))
    with pytest.raises(ValueError,match='closed'):ThicknessReducer(source)
    from app.models3d import Reconstruction
    with pytest.raises(ValueError,match='multivista'):Reconstruction(asset_id='x',preserve_thin_parts=True)


def test_vehicle_body_protection_preserves_wheel_ids_and_total_budget():
    from app.vehicle_structure import constrained_vehicle_lod
    body=trimesh.creation.icosphere(subdivisions=3);body.apply_scale([.7,.4,1]);body.apply_translation([0,.7,0])
    result,report=constrained_vehicle_lod(body,[.7,.6,-.6,.3,.25,.15],1500,16,body_reducer=ThicknessReducer(body))
    assert len(result.faces)<=1500 and result.is_watertight
    assert set(np.unique(result.vertex_attributes['_PART_ID']))==set(range(9))
    assert report['body_closure']['detail_protection']['weighted'] is True
