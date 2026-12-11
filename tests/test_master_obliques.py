import numpy as np
import pytest
from app.shape_bands import deform_height_bands,screen_shape
from app.oblique_sources import coherent_oblique_sources,screen_paint


def test_shape_deformation_preserves_height_identity_and_bounds():
    points=np.array([[-1,0,-1],[1,1,1],[.5,2,.5]]);bounds=np.array([[-1,0,-1],[1,2,1]])
    assert np.array_equal(deform_height_bands(points,bounds,np.zeros(6)),points)
    result=deform_height_bands(points,bounds,np.full(6,.04))
    assert np.array_equal(result[:,1],points[:,1])
    assert np.allclose(result[:,[0,2]],points[:,[0,2]]*1.04)
    with pytest.raises(ValueError):deform_height_bands(points,bounds,np.ones(6))


def test_shape_screen_requires_reserved_gain_and_no_one_view_regression():
    roles=('front','left','back','right','front_left','back_left','back_right','front_right')
    a={r:dict(iou=.8,contour_pixels=5) for r in roles};b={r:dict(iou=.81,contour_pixels=4.5) for r in roles}
    assert screen_shape(a,b,True)['accepted']
    b['front']['contour_pixels']=6
    assert not screen_shape(a,b,True)['accepted']
    assert not screen_shape(a,a,True)['accepted']
    assert not screen_shape(a,b,False)['accepted']


def paint():
    base=np.full((4,3),.7);colors=np.array([np.full((4,3),.72),np.full((4,3),.74)]);weights=np.array([[.2,.8,.3,.3],[.8,.2,.9,.9]])
    return [base,colors,weights,np.zeros((2,4),bool),np.array([0,0,1,1]),[1]]


def test_patch_selection_keeps_one_oblique_source_and_bounds_color_change():
    args=paint();result,changed,report=coherent_oblique_sources(*args)
    assert changed[2:].all() and np.allclose(result[2:],.72)
    assert np.max(np.abs(result-args[0]))<=.06
    assert not report['estimated_colors']


@pytest.mark.parametrize('failure',['invisible','source_art','incompatible','cardinal_wins'])
def test_oblique_reassignment_abstains_on_unsupported_samples(failure):
    args=paint()
    if failure=='invisible':args[2][0]=0
    if failure=='source_art':args[3][1]=True
    if failure=='incompatible':args[1][1]=.1
    if failure=='cardinal_wins':args[2][0]=1;args[2][1]=.1
    output,changed,_=coherent_oblique_sources(*args)
    assert not changed.any() and np.array_equal(output,args[0])


def test_paint_screen_requires_real_reserved_gain_and_preservation():
    a={'left':.1,'right':.1};b={'left':.1,'right':.09}
    assert screen_paint(a,b,['right'],10,True)['accepted']
    assert not screen_paint(a,b,['right'],0,True)['accepted']
    assert not screen_paint(a,b,['right'],10,False)['accepted']
    b['left']=.12
    assert not screen_paint(a,b,['right'],10,True)['accepted']


def test_head_crop_preflight_rejects_inconsistent_identity_and_missing_sources():
    from app.head_crops import head_crop_contract
    mask=np.zeros((100,100),np.uint8);mask[25:75,25:75]=255
    masks={r:mask.copy() for r in ('front','left','right')}
    assert head_crop_contract(masks,.1)['accepted']
    assert head_crop_contract(masks,.1)['roles']==['front','left','right']
    assert not head_crop_contract(masks,.8)['accepted']
    masks['left'][:]=255
    assert not head_crop_contract(masks,.1)['accepted']
    del masks['right']
    assert not head_crop_contract(masks,.1)['accepted']


def test_upper_surface_control_keeps_a_connected_region_without_projection_holes():
    import trimesh
    from app.head_crops import connected_upper_surface
    head=trimesh.creation.icosphere(subdivisions=2);head.apply_translation([0,2,0]);rod=trimesh.creation.box([.02,4,.02]);rod.apply_translation([4,2,0]);source=trimesh.util.concatenate([head,rod])
    result=connected_upper_surface(source,1.5)
    assert result.body_count==1 and result.bounds[1,0]<2
    assert np.all(result.triangles_center[:,1]>=1.5)
    assert len(result.faces)==int((head.triangles_center[:,1]>=1.5).sum())
    with pytest.raises(ValueError):connected_upper_surface(source,10)


def test_regional_transfer_preserves_topology_boundary_and_other_components():
    import trimesh
    from app.regional_transfer import transfer_region
    mesh=trimesh.creation.icosphere(subdivisions=2);target=mesh.copy();target.apply_scale(.96);selected=mesh.vertices[:,1]>0
    result,report=transfer_region(mesh,target,selected,.5)
    assert report['moved_vertices']>0 and report['outside_region_exact'] and report['topology_preserved']
    assert np.array_equal(result.vertices[~selected],mesh.vertices[~selected])
    assert np.array_equal(result.faces,mesh.faces)
    extent=np.ptp(mesh.vertices[selected],axis=0).max()
    assert report['maximum_displacement_m']<=extent*.03*.5+1e-10
    with pytest.raises(ValueError):transfer_region(mesh,target,np.zeros(len(mesh.vertices),bool),.5)
    with pytest.raises(ValueError):transfer_region(mesh,target,selected,1)


def test_non_face_object_does_not_use_stale_head_detections_for_paint():
    from app.oblique_sources import needs_head_protection
    assert not needs_head_protection({})
    assert not needs_head_protection(dict(coherent_parts=False,segmented_head=False))
    assert not needs_head_protection(dict(coherent_parts=True,segmented_head=False))
    assert needs_head_protection(dict(segmented_head=True))
