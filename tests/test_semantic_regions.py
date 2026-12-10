import numpy as np,pytest,trimesh
from app.semantic_regions import MultiViewRegion,label_region_triangles,MaskedRegionSampler,select_hat,HAT_PART_ID


def test_region_identity_requires_independent_views_and_preserves_geometry_normals():
    m=trimesh.creation.icosphere(subdivisions=2);m.visual.vertex_colors=[150,100,60,255]
    # Synthetic projections isolate vote counting on a small upper patch.
    mask=np.zeros((512,512),bool);mask[:130,:]=True
    views={r:(None,None,np.eye(4)) for r in ('front','left','back','right')}
    region=MultiViewRegion({r:mask for r in views},views)
    p=np.array([[0,.7,0],[0,-.7,0]])
    assert region.mask(p).tolist()==[True,False]
    with pytest.raises(ValueError):MultiViewRegion({'front':mask},views)
    result,report=label_region_triangles(m,region)
    assert np.array_equal(result.triangles,m.triangles)
    assert np.allclose(result.vertex_normals[result.faces],m.vertex_normals[m.faces])
    labels=result.vertex_attributes['_PART_ID'].reshape(-1)
    assert set(np.unique(labels))=={0,HAT_PART_ID} and np.all(np.ptp(labels[result.faces],axis=1)==0)
    assert 0<report['selected_fraction']<.3


def test_hat_selection_rejects_whole_person_and_small_fruit():
    whole={'box':[50,30,400,480],'label':'hat','score':.99}
    fruit={'box':[220,40,240,60],'label':'hat','score':.99}
    hat={'box':[140,40,350,130],'label':'hat','score':.8}
    assert select_hat([whole,fruit,hat],[50,30,400,480]) is hat
    assert select_hat([whole,fruit],[50,30,400,480]) is None


def test_region_paint_rejects_wrong_source_and_preserves_non_target_parts():
    class Base:
        coverage=[]
        views=[('front',None,None,np.eye(4),None),('left',None,None,np.eye(4),None)]
        def sample_surface(self,p,n):
            self.last_report={};self.last_labels=np.zeros(len(p));self.last_diagnostics={}
            return np.tile([.9,.1,.1],(len(p),1))
        def observations(self,p,n):
            yield 'front',np.tile([.9,.1,.1],(len(p),1)),np.ones(len(p)),np.ones(len(p))
            yield 'left',np.tile([.1,.1,.8],(len(p),1)),np.full(len(p),.5),np.ones(len(p))
    bad=np.zeros((512,512));good=bad.copy();good[250:262,250:262]=1
    sampler=MaskedRegionSampler(Base(),{'front':bad,'left':good},[.7,.5,.2])
    p=np.array([[0,0,0],[.8,.8,0],[0,0,0]])
    color=sampler.sample_surface_parts(p,np.zeros_like(p),np.array([20,20,0]))
    assert np.allclose(color[0],[.1,.1,.8]) # Accepted hat pixels despite a stronger incompatible sample.
    assert np.allclose(color[1],[.7,.5,.2]) and np.allclose(color[2],[.9,.1,.1])
    assert sampler.last_report['masked_region']['prior_fraction']==.5


def test_non_head_regions_preserve_holes_instead_of_turning_face_opening_into_hat():
    from app.region_masks import accept_region_mask
    mask=np.zeros((512,512),bool);mask[100:200,100:220]=True;mask[140:185,130:190]=False
    alpha=np.full((512,512),255)
    accepted,report=accept_region_mask(mask,alpha,[100,100,220,200],.95,[[110,110]],[[160,160]],fill_holes=False)
    assert accepted is not None and report['accepted'] and not accepted[160,160]
    assert accept_region_mask(mask,alpha,[100,100,220,200],.95,[[110,110]],[[160,160]])[0] is None


def test_visible_non_hat_surface_vetoes_majority_of_occluded_hat_projections():
    good=np.ones((512,512),bool);bad=np.zeros_like(good);views={r:(None,None,np.eye(4)) for r in ('front','left','back','right')}
    masks={'front':bad,'left':good,'back':good,'right':good};p=np.array([[0,.7,0]])
    assert MultiViewRegion(masks,views).mask(p)[0]
    depth=np.empty((512,512,4));depth[:]=[0,.7,0,1]
    assert not MultiViewRegion(masks,views,visible_surfaces={'front':depth}).mask(p)[0]
    depth[:]=[0,.7,.5,1] # Foreground occludes this point: it must not veto a hidden surface.
    assert MultiViewRegion(masks,views,visible_surfaces={'front':depth}).mask(p)[0]


def test_whole_triangle_gate_leaves_boundary_faces_unchanged():
    mesh=trimesh.creation.icosphere(subdivisions=2);mesh.visual.vertex_colors=[100,100,100,255]
    mask=np.zeros((512,512),bool);mask[:130,:]=True
    views={r:(None,None,np.eye(4)) for r in ('front','left','back','right')};region=MultiViewRegion({r:mask for r in views},views)
    result,report=label_region_triangles(mesh,region,whole_triangles=True)
    selected=result.vertex_attributes['_PART_ID'].reshape(-1)[result.faces][:,0]==HAT_PART_ID
    assert selected.any() and np.all(region.mask(mesh.triangles[selected].reshape(-1,3)))
    assert np.array_equal(result.triangles,mesh.triangles)


def test_unobserved_uncertain_region_can_preserve_existing_detail():
    class Base:
        coverage=[];views=[('front',None,None,np.eye(4),None)]
        def sample_surface(self,p,n):
            self.last_report={};self.last_labels=np.zeros(len(p));self.last_diagnostics={}
            return np.tile([.1,.2,.7],(len(p),1))
        def observations(self,p,n):
            yield 'front',np.zeros_like(p),np.ones(len(p)),np.ones(len(p))
    sampler=MaskedRegionSampler(Base(),{'front':np.zeros((512,512))},[.7,.5,.2],preserve_unobserved=True)
    color=sampler.sample_surface_parts(np.array([[0,0,0]]),np.array([[0,0,1]]),np.array([20]))
    assert np.allclose(color,[.1,.2,.7]) and sampler.last_report['masked_region']['prior_fraction']==0
    assert sampler.last_report['masked_region']['unobserved_preserved_fraction']==1
