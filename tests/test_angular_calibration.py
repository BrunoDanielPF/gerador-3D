import json
import numpy as np
import trimesh
from app.texturing import pose_matrix,SurfaceRenderer
from app.head_projection import project_pixels
from app.angular_calibration import orbit_view,angular_calibration,rendered_contour_metrics


def fixture():
    mesh=trimesh.creation.icosphere(subdivisions=2);mesh.apply_scale([.8,.6,.9])
    box=trimesh.creation.box([.35,.4,.45]);box.apply_translation([.7,.2,.2])
    mesh=trimesh.util.concatenate([mesh,box]);mesh.visual.vertex_colors=[170,120,60,255]
    views={r:dict(matrix=pose_matrix(eye,[0,0,0]),position=eye,scale=512) for r,eye in
           [('front',[0,-4,0]),('oblique',[3,-3,.5]),('side',[4,0,0])]}
    points=[[-.25,-.2,.25],[.25,-.2,.25],[-.15,-.4,-.1],[.15,-.4,-.1]]
    tracks={str(i):[dict(role=r,pixel=project_pixels([p],v['matrix'])[0].tolist()) for r,v in views.items()] for i,p in enumerate(points)}
    renderer=SurfaceRenderer(mesh)
    try:masks={r:(renderer.render(v['matrix'],512,positions=True)[:,:,3]>.5,)*2 for r,v in views.items()}
    finally:renderer.close()
    return mesh,views,masks,tracks,points


def test_orbit_rotates_camera_frame_around_center_and_keeps_distance():
    mesh,views,_,_,_=fixture();view=views['oblique'];center=mesh.bounds.mean(0)
    changed=orbit_view(view,center,[4,0,0,0,0]);returned=orbit_view(changed,center,[-4,0,0,0,0])
    assert np.allclose(returned['matrix'],view['matrix']) and np.allclose(returned['position'],view['position'])
    assert np.isclose(np.linalg.norm(np.asarray(changed['position'])-center),np.linalg.norm(np.asarray(view['position'])-center))
    assert np.allclose(project_pixels([center],changed['matrix']),project_pixels([center],view['matrix']))


def test_actual_rerender_is_required_and_consistent_views_are_not_false_progress():
    mesh,views,masks,tracks,_=fixture();report=angular_calibration(mesh,views,masks,tracks,['0','1'])
    assert not report['accepted'] and not report['automatic_application']
    assert report['validation_before']['mean_pixels']<1e-5
    assert report['validation_after']['mean_pixels']<1
    assert report['corrections']['front']==[0,0,0,0,0]
    assert all('symmetric_pixels' in c['after'] for c in report['contours'].values())
    json.dumps(report,allow_nan=False)


def test_angular_validation_points_do_not_change_the_fitted_camera():
    mesh,views,masks,tracks,_=fixture();a=angular_calibration(mesh,views,masks,tracks,['0','1'])
    tracks['2'][2]['pixel'][0]+=60
    b=angular_calibration(mesh,views,masks,tracks,['0','1'])
    assert not b['accepted']
    for r in views:assert np.allclose(a['corrections'][r],b['corrections'][r])
    assert b['validation_after']['mean_pixels']>a['validation_after']['mean_pixels']+1


def test_bounded_angle_reduces_known_angular_error_on_reserved_points():
    mesh,views,masks,_,points=fixture();center=mesh.bounds.mean(0)
    corrected={r:orbit_view(v,center,[0,0,0,0,0] if r=='front' else [3,-1,0,0,0]) for r,v in views.items()}
    renderer=SurfaceRenderer(mesh)
    try:
        masks={r:(masks[r][0],renderer.render(v['matrix'],512,positions=True)[:,:,3]>.5) for r,v in corrected.items()}
    finally:renderer.close()
    tracks={str(i):[dict(role=r,pixel=project_pixels([p],v['matrix'])[0].tolist()) for r,v in corrected.items()] for i,p in enumerate(points)}
    report=angular_calibration(mesh,views,masks,tracks,['0','1'],max_shift=.01,max_scale=.0001)
    assert report['validation_after']['mean_pixels']<report['validation_before']['mean_pixels']*.5
    assert all(abs(c[0])<=6.00001 and abs(c[1])<=6.00001 for c in report['corrections'].values())


def test_invalid_angular_inputs_abstain_and_empty_contours_have_no_fake_error():
    mesh,views,masks,tracks,_=fixture();tracks['2'][0]['pixel'][0]=float('nan')
    result=angular_calibration(mesh,views,masks,tracks,['0','1'])
    assert not result['accepted'];json.dumps(result,allow_nan=False)
    empty=np.zeros((512,512),bool)
    assert rendered_contour_metrics(empty,empty)['symmetric_pixels'] is None
