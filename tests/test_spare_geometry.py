import numpy as np
import pytest
import trimesh
from app.texturing import pose_matrix
from app.spare_geometry import projected_spare_box,fit_spare_volume,spare_primitive,remove_spare_volume,select_spare


def setup_observations():
    cameras={r:pose_matrix(eye,[0,1,0],(0,1,0)) for r,eye in [('back',[0,1,-4]),('back_left',[2,1,-3]),('back_right',[-2,1,-3])]}
    parameters=np.array([0,.6,-.8,.26,.16])
    detections={r:[dict(label='a wheel',score=.8,box=projected_spare_box(parameters,m).tolist()),
                   dict(label='a wheel',score=.95,box=[190,390,260,470])] for r,m in cameras.items()}
    return cameras,detections,parameters


def test_spare_fit_uses_two_views_and_validates_a_third_without_road_wheel_confusion():
    cameras,detections,expected=setup_observations();initial=expected+[.01,-.01,.01,.01,-.02]
    parameters,report=fit_spare_volume(cameras,detections,initial)
    assert report['accepted'] and report['observations']['back_right']['held_out']
    assert np.allclose(parameters,expected,atol=.005)
    assert all(r['rms_pixels']<.1 for r in report['observations'].values())
    assert select_spare(detections['back'])['score']==.8


def test_spare_holdout_does_not_change_fitted_depth_and_missing_views_abstain():
    cameras,detections,initial=setup_observations();a,_=fit_spare_volume(cameras,detections,initial)
    detections['back_right'][0]['box']=np.asarray(detections['back_right'][0]['box'])+[35,0,35,0]
    b,report=fit_spare_volume(cameras,detections,initial)
    assert np.allclose(a,b) and not report['accepted']
    detections['back_right']=[]
    assert fit_spare_volume(cameras,detections,initial)[0] is None


def test_structural_spare_stays_closed_and_open_sources_are_not_silently_repaired():
    parameters=[0,0,-.55,.2,.15];spare=spare_primitive(parameters)
    assert spare.is_watertight and len(spare.split())==2
    box=trimesh.creation.box();body=remove_spare_volume(box,parameters)
    assert body.is_watertight and body.volume<box.volume
    supported=remove_spare_volume(box,parameters,backplate=True)
    assert supported.is_watertight and supported.volume>body.volume
    assert np.allclose(supported.bounds,box.bounds)
    opened=box.copy();opened.update_faces(np.arange(len(box.faces)-1))
    with pytest.raises(ValueError,match='closed body'):remove_spare_volume(opened,parameters)

def test_spare_gate_requires_closed_body_at_each_budget():
    from app.spare_geometry import spare_lod_report
    body=trimesh.creation.icosphere(subdivisions=3)
    spare=spare_primitive([0,0,-.55,.2,.15])
    metrics=spare_lod_report(body,spare)
    assert [r['budget'] for r in metrics]==[8000,4000,2000]
    assert all(r['passed'] and r['candidate_triangles']<=r['budget'] for r in metrics)
    body.update_faces(np.arange(len(body.faces)-1))
    metrics=spare_lod_report(body,spare)
    assert not metrics[0]['passed'] and not metrics[0]['body_closed']
    assert all(r['spare_closed'] for r in metrics)


def test_closed_lod_removes_zero_area_facets_but_does_not_fill_real_holes(monkeypatch):
    from app.spare_geometry import closed_body_lod
    source=trimesh.creation.icosphere(subdivisions=3)
    reduced=trimesh.creation.icosphere(subdivisions=2)
    damaged=trimesh.Trimesh(reduced.vertices,np.vstack([reduced.faces,[0,0,0]]),process=False)
    monkeypatch.setattr(trimesh.Trimesh,'simplify_quadric_decimation',lambda *_args,**_kwargs:damaged.copy())
    output,report=closed_body_lod(source,350)
    assert output.is_watertight and output.is_winding_consistent and len(output.faces)<=350
    assert report['maximum_export_quantization']<1e-6
    damaged=trimesh.Trimesh(reduced.vertices,reduced.faces[:-1],process=False)
    with pytest.raises(ValueError,match='solid validation'):closed_body_lod(source,350)


def test_panel_prior_preserves_outer_bounds_and_closed_lods_keep_parts_separate():
    from app.spare_geometry import closed_body_lod,spare_lod_report,spare_parts
    source=trimesh.creation.box();parameters=[0,0,-.55,.2,.15]
    body=remove_spare_volume(source,parameters,junction_panel=True)
    assert body.is_watertight and np.allclose(body.bounds,source.bounds)
    parts=spare_parts(parameters)
    assert set(parts)=={'tire','hub'} and all(part.is_watertight for part in parts.values())
    rows=spare_lod_report(body,spare_primitive(parameters),closed=True)
    assert all(r['passed'] and r['cleanup']['after_closed'] for r in rows)


def test_smooth_junction_keeps_front_lower_strip_and_topology_exactly_fixed():
    from app.spare_geometry import flatten_spare_junction
    mesh=trimesh.creation.icosphere(subdivisions=3);parameters=[0,0,-.65,.35,.15]
    changed,report=flatten_spare_junction(mesh,parameters)
    protected=(mesh.vertices[:,2]>=parameters[2]+parameters[4]*.55)|(mesh.vertices[:,1]<=-parameters[3]*.98)|(np.abs(mesh.vertices[:,0])>parameters[3]*1.42)
    assert np.array_equal(changed.vertices[protected],mesh.vertices[protected])
    assert np.array_equal(changed.faces,mesh.faces) and changed.is_watertight and changed.is_winding_consistent
    assert report['maximum_displacement']>0 and np.all(changed.vertices[:,2]>=mesh.vertices[:,2])
    assert np.array_equal(changed.vertices[:,:2],mesh.vertices[:,:2])
    with pytest.raises(ValueError):flatten_spare_junction(mesh,parameters,strength=1)



def test_closed_lod_separates_singular_contact_with_bounded_displacement(monkeypatch):
    from app.solid_lod import closed_body_lod
    first=trimesh.convex.convex_hull([[0,0,0],[1,0,0],[0,1,0],[0,0,1]])
    second=trimesh.convex.convex_hull([[0,0,0],[1,0,0],[0,-1,0],[0,0,-1]])
    touching=trimesh.util.concatenate([first,second])
    assert touching.is_watertight  # Index-only closure misses the shared edge.
    valid=trimesh.creation.icosphere(subdivisions=2);source=trimesh.creation.icosphere(subdivisions=3)
    attempts=[]
    def reduce(*args,**kwargs):
        attempts.append(kwargs['face_count']);return touching.copy() if len(attempts)==1 else valid.copy()
    monkeypatch.setattr(trimesh.Trimesh,'simplify_quadric_decimation',reduce)
    output,report=closed_body_lod(source,350)
    _,indices=np.unique(np.asarray(output.vertices,dtype='float32'),axis=0,return_inverse=True)
    _,counts=np.unique(np.sort(indices[output.edges],axis=1),axis=0,return_counts=True)
    assert np.all(counts==2) and output.is_watertight
    assert report['separated_contact_vertices']>0 and 0<report['maximum_contact_displacement']<source.extents.max()*5e-6
    assert report['reduction_attempts']==1
