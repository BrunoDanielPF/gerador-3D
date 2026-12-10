import numpy as np
import pytest
import trimesh
from app.texturing import pose_matrix
from app.head_projection import project_pixels
from app.surface_anchors import SurfaceAnchorFitter,localized_deformation,triangulate,smooth_depth_warp,validate_feature_track,image_shift_probe,fit_free_feature


def test_visible_surface_anchor_recovers_a_known_point_and_rejects_conflicts():
    mesh=trimesh.creation.icosphere(subdivisions=2);mesh.visual.vertex_colors=[180,130,65,255]
    index=np.argmin(np.linalg.norm(mesh.vertices-[.7,-.7,0],axis=1));point=mesh.vertices[index]
    views={r:dict(matrix=pose_matrix(eye,[0,0,0]),position=eye,scale=512) for r,eye in [('front',[0,-4,0]),('side',[4,0,0])]}
    observations=[dict(role=r,pixel=project_pixels([point],v['matrix'])[0].tolist()) for r,v in views.items()]
    assert np.allclose(triangulate([dict(o,matrix=views[o['role']]['matrix']) for o in observations]),point,atol=1e-8)
    fitter=SurfaceAnchorFitter(mesh,views);fit=fitter.fit(observations)
    assert fit['accepted'] and max(e['pixels'] for e in fit['errors'])<1
    assert np.allclose(fit['point'],point,atol=.02)
    assert fitter.observed_surface_point('front',[-1,20]) is None
    assert fitter.observed_surface_point('front',observations[0]['pixel']) is not None
    conflicting=[dict(observations[0]),dict(observations[1],pixel=[50,50])]
    assert not fitter.fit(conflicting,max_normalized_error=.01)['accepted']
    assert not fitter.fit(observations[:1])['accepted']


def test_local_deformation_is_bounded_and_keeps_protected_vertices_and_topology():
    mesh=trimesh.creation.icosphere(subdivisions=2)
    controls=np.array([[0,0,1],[0,0,-1]]);targets=controls+np.array([[0,.5,0],[0,0,0]])
    weights=(mesh.vertices[:,2]>.1).astype(float)
    result,report=localized_deformation(mesh,controls,targets,.5,.03,weights,strength=.5)
    assert report['accepted'] and report['max_displacement']<=.03000001
    assert np.array_equal(mesh.faces,result.faces)
    assert np.array_equal(mesh.vertices[weights==0],result.vertices[weights==0])
    with pytest.raises(ValueError):localized_deformation(mesh,[controls[0],controls[0]],targets,.5,.03)


def test_depth_warp_keeps_outside_height_band_exactly_fixed_and_bounds_motion():
    mesh=trimesh.creation.icosphere(subdivisions=2)
    result,report=smooth_depth_warp(mesh,[0,-.7,.4],[.5,.5],(.1,.8),.03)
    protected=(mesh.vertices[:,2]<=.1)|(mesh.vertices[:,2]>=.8)
    assert report['accepted'] and report['max_displacement']<=.03000001
    assert np.array_equal(mesh.vertices[protected],result.vertices[protected])
    assert np.array_equal(mesh.vertices[:,[0,2]],result.vertices[:,[0,2]])


def test_unchanged_preexisting_degenerate_face_is_not_a_new_geometry_failure():
    mesh=trimesh.Trimesh(vertices=[[0,0,0],[1,0,0],[0,1,0]],faces=[[0,1,2],[0,0,0]],process=False)
    _,report=smooth_depth_warp(mesh,[0,0,0],[1,1],(-1,1),0)
    assert report['accepted'] and report['existing_degenerate_triangles']==1
    assert report['reversed_triangles']==report['collapsed_triangles']==0


def test_three_view_track_predicts_omitted_observations_and_flags_an_outlier():
    mesh=trimesh.creation.icosphere(subdivisions=2);mesh.visual.vertex_colors=[180,130,65,255]
    point=mesh.vertices[np.argmin(np.linalg.norm(mesh.vertices-[.7,-.7,0],axis=1))]
    views={r:dict(matrix=pose_matrix(eye,[0,0,0]),position=eye,scale=512) for r,eye in [('front',[0,-4,0]),('oblique',[3,-3,1]),('side',[4,0,0])]}
    observations=[dict(role=r,pixel=project_pixels([point],v['matrix'])[0].tolist()) for r,v in views.items()]
    fitter=SurfaceAnchorFitter(mesh,views);report=validate_feature_track(fitter,observations)
    assert report['accepted'] and report['max_held_out_normalized_error']<.001
    assert all(h['role'] not in h['training_roles'] for h in report['leave_one_view_out'])
    bad=validate_feature_track(fitter,observations[:2]+[dict(role='side',pixel=[60,60])])
    assert not bad['accepted'] and bad['classification']=='view_or_feature_inconsistency'
    assert not validate_feature_track(fitter,observations[:2])['accepted']


def test_one_point_camera_shift_cannot_approve_a_damaged_contour():
    mask=np.zeros((256,256),bool);mask[80:140,80:140]=True
    report=image_shift_probe(mask,mask,[130,100],[100,100])
    assert report['sweep'][0]['silhouette_iou']==1
    full=report['sweep'][-1]
    assert full['eye_residual_pixels']==0 and not full['passes_contour_gate']
    assert not report['automatic_application']


def test_degenerate_camera_baselines_are_rejected_and_report_json_stays_finite():
    import json
    mesh=trimesh.creation.icosphere(subdivisions=1);mesh.visual.vertex_colors=[180,130,65,255]
    camera=dict(matrix=pose_matrix([0,-4,0],[0,0,0]),position=[0,-4,0],scale=512)
    views={r:camera for r in ('front','copy1','copy2')};point=[.2,-.8,0]
    observations=[dict(role=r,pixel=project_pixels([point],v['matrix'])[0].tolist()) for r,v in views.items()]
    report=validate_feature_track(SurfaceAnchorFitter(mesh,views),observations)
    assert not report['accepted'] and report['classification']=='unstable_cameras'
    json.dumps(report,allow_nan=False)


def test_invalid_candidate_cannot_create_nonfinite_triangulation_output():
    import json
    views={r:dict(matrix=pose_matrix(eye,[0,0,0]),position=eye) for r,eye in [('front',[0,-4,0]),('side',[4,0,0])]}
    report=fit_free_feature(views,[dict(role='front',pixel=[float('nan'),200]),dict(role='side',pixel=[200,200])])
    assert not report['accepted']
    json.dumps(report,allow_nan=False)
