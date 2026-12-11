"""Explicit landmark identities, independent validation and bounded shape trials.

Annotations are evidence supplied to the experiment, not model predictions.
Image agreement does not establish anatomical or physical ground truth.
"""
import numpy as np
from app.head_projection import project_pixels
from app.surface_anchors import fit_free_feature


def register_head_projection(matrix, rendered_mask, reference_mask):
    """Bounded image-plane registration using silhouette only, never landmarks."""
    from scipy.ndimage import affine_transform
    from scipy.optimize import minimize
    source=np.asarray(rendered_mask,bool);target=np.asarray(reference_mask,bool)
    if source.shape!=(512,512) or target.shape!=source.shape or not source.any() or not target.any():
        raise ValueError('Two nonempty 512px head silhouettes required.')
    yy,xx=np.nonzero(target);center=np.array([(xx.min()+xx.max())/2,(yy.min()+yy.max())/2])
    def warp(parameters):
        dx,dy,scale=parameters
        offset=center[::-1]-(center[::-1]+np.array([dy,dx]))/scale
        return affine_transform(source.astype(np.uint8),np.eye(2)/scale,offset=offset,order=0,mode='constant')>0
    def objective(parameters):
        mask=warp(parameters)
        return 1-float((mask&target).sum()/max(1,(mask|target).sum()))
    initial=np.array([0.,0.,1.]);start=objective(initial)
    fit=minimize(objective,initial,method='Powell',bounds=[(-8,8),(-8,8),(.94,1.06)],options=dict(maxfev=350,xtol=.025,ftol=1e-5))
    parameters=fit.x if fit.fun<start else initial
    dx,dy,scale=parameters;pixel_offset=(1-scale)*center+np.array([dx,dy])
    transform=np.eye(4);transform[0,0]=scale;transform[1,1]=scale
    transform[0,3]=scale-1+2*pixel_offset[0]/511
    transform[1,3]=1-scale-2*pixel_offset[1]/511
    return transform@np.asarray(matrix),dict(parameters=parameters.tolist(),iou_before=1-start,iou_after=1-objective(parameters),
        optimizer_success=bool(fit.success),uses_landmarks=False,uses_reserved_silhouettes=True,
        limitation='Local focal/principal-point diagnostic on a head silhouette; not validated physical camera calibration or a production geometry correction.')


def evaluate_track(views, training, validation, fitter=None, uncertainty=2.):
    roles=[o['role'] for o in training]
    held=[o['role'] for o in validation]
    if len(set(roles))<2 or len(roles)!=len(set(roles)) or not held or set(roles)&set(held):
        raise ValueError('Distinct training views and disjoint validation views required.')
    if not 0<uncertainty<=4:raise ValueError('Explicit source annotation uncertainty required.')
    for observation in training+validation:
        pixel=np.asarray(observation['pixel'],float)
        if pixel.shape!=(2,) or not np.isfinite(pixel).all() or np.any(pixel<0) or np.any(pixel>511):
            raise ValueError('Finite reference pixel required.')
    report=dict(training=training,validation=validation,training_roles=roles,validation_roles=held,
        geometry_eligible=False,training_eligible=False,semantic_identity_source='Explicit assisted annotation; not an automatic semantic detector.')
    free=fit_free_feature(views,training);report['free']=free
    if 'point' not in free:return dict(report,classification='unstable_triangulation')
    # Perturb training only. Reserved locations never influence the 3D point.
    sensitivity=[]
    for index in range(len(training)):
        for axis in (0,1):
            for sign in (-1,1):
                jitter=[dict(o,pixel=list(o['pixel'])) for o in training]
                jitter[index]['pixel'][axis]+=sign*uncertainty
                fit=fit_free_feature(views,jitter)
                if not fit.get('accepted'):return dict(report,classification='unstable_annotation_perturbation')
                sensitivity.append(max(float(np.linalg.norm(project_pixels([fit['point']],views[r]['matrix'])[0]-project_pixels([free['point']],views[r]['matrix'])[0])) for r in held))
    report['training_perturbation_max_prediction_pixels']=max(sensitivity)
    report['reserved_free']=[dict(role=o['role'],observed=o['pixel'],predicted=project_pixels([free['point']],views[o['role']]['matrix'])[0].tolist(),
        pixels=float(np.linalg.norm(project_pixels([free['point']],views[o['role']]['matrix'])[0]-o['pixel']))) for o in validation]
    training_consistent=bool(free['accepted'] and max(e['pixels'] for e in free['errors'])<=4 and max(sensitivity)<=4)
    consistent=bool(training_consistent and max(e['pixels'] for e in report['reserved_free'])<=6)
    report['training_consistent']=training_consistent
    report['free_consistent']=consistent
    if fitter is not None:
        surface=fitter.fit(training,max_normalized_error=6/512);report['surface']=surface
        if 'point' in surface:
            report['training_eligible']=training_consistent
            report['reserved_surface']=[dict(role=o['role'],pixels=float(np.linalg.norm(project_pixels([surface['point']],views[o['role']]['matrix'])[0]-o['pixel'])),
                predicted=project_pixels([surface['point']],views[o['role']]['matrix'])[0].tolist(),observed=o['pixel']) for o in validation]
            visible=bool(fitter.visibility([surface['point']],[fitter.mesh.face_normals[surface['face']]],validation)[0])
            report['reserved_surface_visible']=visible
            report['geometry_eligible']=bool(consistent and visible)
    report['classification']='consistent_free_point' if consistent else 'reference_camera_or_annotation_disagreement'
    if report['geometry_eligible']:report['classification']='eligible_for_bounded_surface_trial'
    return report


def displacement_field(points, controls, targets, radius, maximum, weights=None, strength=1.):
    points=np.asarray(points,float);controls=np.asarray(controls,float);targets=np.asarray(targets,float)
    if points.ndim!=2 or points.shape[1]!=3 or controls.ndim!=2 or controls.shape[1]!=3 or controls.shape!=targets.shape or not len(controls):
        raise ValueError('Matching 3D controls and targets required.')
    if not all(np.isfinite(v).all() for v in (points,controls,targets)) or not np.isfinite([radius,maximum,strength]).all() or radius<=0 or maximum<=0 or not 0<=strength<=1:
        raise ValueError('Finite bounded displacement required.')
    kernel=np.exp(-np.sum((controls[:,None]-controls[None,:])**2,axis=2)/(2*radius**2))
    if np.linalg.cond(kernel)>1e8:raise ValueError('Ambiguous controls.')
    coefficients=np.linalg.solve(kernel+np.eye(len(controls))*1e-6,targets-controls)
    field=np.exp(-np.sum((points[:,None]-controls[None,:])**2,axis=2)/(2*radius**2))@coefficients*strength
    length=np.linalg.norm(field,axis=1);field*=np.minimum(1,maximum/np.maximum(length,1e-12))[:,None]
    if weights is not None:
        weights=np.asarray(weights,float)
        if weights.shape!=(len(points),) or not np.isfinite(weights).all() or np.any((weights<0)|(weights>1)):raise ValueError('One bounded weight per point required.')
        field*=weights[:,None]
    return field


def screen_shape_trial(reserved, global_stable, regional_stable, mesh_valid, visible):
    if not reserved:return dict(accepted=False,reason='No reserved surface anchors.')
    before=float(np.median([e['before'] for e in reserved]));after=float(np.median([e['after'] for e in reserved]))
    accepted=bool(before>0 and after<=before*.8 and len({e['role'] for e in reserved})>=2
        and all(e['after']<=min(6,e['before']+2) for e in reserved)
        and global_stable and regional_stable and mesh_valid and visible)
    return dict(accepted=accepted,median_before=before,median_after=after,global_promotion=False,
        reason='Reserved anchors and silhouette checks passed; visual review still required.' if accepted else 'Reserved anchor, visibility, local/global contour or mesh criterion failed.')
