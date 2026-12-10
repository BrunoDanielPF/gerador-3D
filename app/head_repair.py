"""Paint-only canonical head sources; no independent oblique crop refitting."""
import numpy as np
from scipy.ndimage import map_coordinates
from app.head_projection import project_pixels


def consensus_eye_cleanup(points,normals,colors,region,sampler,reference_features,rendered_features,protected=None):
    """Reject dark eye-like marks contradicted in two views and supported in none."""
    from scipy.spatial import cKDTree
    head=region.mask(points)
    if protected is not None:head&=~protected
    index=np.flatnonzero(head&(colors.mean(axis=1)<.32));support=np.zeros(len(index),int);conflict=np.zeros(len(index),int)
    def inside(pixel,features):
        result=np.zeros(len(pixel),bool)
        for f in features:
            box=np.asarray(f['box']);result|=np.all((pixel>=box[:2])&(pixel<=box[2:]),axis=1)
        return result
    for role,color,weight,facing in sampler.observations(points[index],normals[index]):
        matrix=next(v[3] for v in sampler.views if v[0]==role);pixel=project_pixels(points[index],matrix);visible=weight>.0001
        expected=inside(pixel,reference_features.get(role,[]));detected=inside(pixel,rendered_features.get(role,[]))
        support+=visible&expected;conflict+=visible&detected&~expected
    targets=index[(conflict>=2)&(support==0)];output=colors.copy();changed=np.zeros(len(points),bool)
    donors=head&(colors[:,0]>.55)&(colors[:,1]>.25)&(colors.mean(axis=1)>.4)
    if len(targets) and donors.sum()>=8:
        distance,nearest=cKDTree(points[donors]).query(points[targets],k=8);limit=float(np.ptp(points[head],axis=0).max())*.15
        use=distance[:,0]<limit;selected=targets[use];output[selected]=np.median(colors[donors][nearest[use]],axis=1);changed[selected]=True
    return output,changed,dict(method='consensus',dark_texels=len(index),two_view_conflicts=int((conflict>=2).sum()),supported_dark_texels=int((support>0).sum()),replaced_texels=int(changed.sum()),
        outside_scope_unchanged=bool(np.array_equal(output[~changed],colors[~changed])),estimated_colors=bool(changed.any()),geometry_changed=False,
        limitation='Closed-eye-like dark components and source footprints, not general semantic eye identity. Contradicted marks receive estimated neighboring fur; all views must be re-evaluated.')


def anchored_eye_cleanup(points,normals,colors,region,eye_anchors,eye_radius,front_matrix,nose_box,protected=None,protection_anchors=()):
    """Remove only dark marks outside two frontal surface anchors; never add an eye."""
    from scipy.spatial import cKDTree
    head=region.mask(points)
    if protected is not None:head&=~protected
    anchors=np.asarray(eye_anchors,float)
    if anchors.shape!=(2,3) or eye_radius<=0:raise ValueError('Two bounded eye anchors are required.')
    allowed=np.vstack([anchors,np.asarray(protection_anchors).reshape(-1,3)])
    distance=np.linalg.norm(points[:,None,:]-allowed[None,:,:],axis=2).min(axis=1)
    band=np.abs(points[:,1]-anchors[:,1].mean())<eye_radius
    pixel=project_pixels(points,front_matrix);nose=np.asarray(nose_box);muzzle=np.all((pixel>=nose[:2])&(pixel<=nose[2:]),axis=1)
    dark=colors.mean(axis=1)<.32
    rejected=head&band&dark&(distance>eye_radius)&~muzzle
    donors=head&band&(colors[:,0]>.55)&(colors[:,1]>.25)&(colors.mean(axis=1)>.4)&~dark
    output=colors.copy();changed=np.zeros(len(points),bool)
    if donors.sum()>=8 and rejected.any():
        tree=cKDTree(points[donors]);dist,nearest=tree.query(points[rejected],k=8);nearby=np.median(colors[donors][nearest],axis=1)
        use=dist[:,0]<eye_radius*2
        selected=np.flatnonzero(rejected)[use];output[selected]=nearby[use];changed[selected]=True
    return output,changed,dict(dark_candidates=int(rejected.sum()),replaced_texels=int(changed.sum()),eye_radius=float(eye_radius),outside_scope_unchanged=bool(np.array_equal(output[~changed],colors[~changed])),
        geometry_changed=False,estimated_colors=bool(changed.any()),limitation='Local fur colors estimated from neighboring surface samples. Frontal anchors can be misplaced; side-view evaluation must reject erased or displaced legitimate eyes.')


def canonical_head_layer(points,normals,colors,region,sampler,masks,front_threshold=.45,protected=None):
    selected=region.mask(points)
    if protected is not None:selected&=~protected
    index=np.flatnonzero(selected);output=colors.copy();assigned=np.zeros(len(index),bool);best=np.zeros(len(index));source=np.full(len(index),-1)
    observations=list(sampler.observations(points[index],normals[index]))
    valid={}
    for i,(role,color,weight,facing) in enumerate(observations):
        matrix=next(v[3] for v in sampler.views if v[0]==role);pixel=project_pixels(points[index],matrix)
        inside=map_coordinates((np.asarray(masks[role])>128).astype(float),[pixel[:,1],pixel[:,0]],order=0,mode='constant',cval=0)>.5
        valid[role]=inside&(weight>.0001)
        if role=='front':
            use=valid[role]&(facing>=front_threshold);output[index[use]]=color[use];assigned|=use;source[use]=i
    for i,(role,color,weight,facing) in enumerate(observations):
        if role=='front':continue
        use=(~assigned)&valid[role]&(facing>.25)&(weight>best)
        output[index[use]]=color[use];best[use]=weight[use];source[use]=i
    changed=np.zeros(len(points),bool);changed[index[source>=0]]=True
    return output,changed,dict(region_texels=len(index),supported_texels=int((source>=0).sum()),source_texels={role:int((source==i).sum()) for i,(role,*_) in enumerate(observations)},
        unobserved_unchanged=True,outside_region_unchanged=bool(np.array_equal(output[~changed],colors[~changed])),
        front_threshold=front_threshold,geometry_changed=False,estimated_colors=False,
        limitation='Fixed global front/side projections with source masks; no oblique crop fit and no invention of hidden facial details.')
