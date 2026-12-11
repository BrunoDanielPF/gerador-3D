"""Bounded 3D envelope registration; no image warp or asset mutation."""
import cv2
import numpy as np
from scipy.ndimage import binary_erosion,distance_transform_edt
from scipy.optimize import minimize
from app.head_projection import project_pixels


def envelope_mask(points,matrix,size=256):
    points=np.asarray(points,float);matrix=np.asarray(matrix,float)
    if points.ndim!=2 or points.shape[1]!=3 or len(points)<4 or matrix.shape!=(4,4) or not np.isfinite(points).all() or not np.isfinite(matrix).all():
        raise ValueError('Finite 3D points and projection matrix required.')
    clip=np.c_[points,np.ones(len(points))]@matrix.T
    if np.any(clip[:,3]<=1e-5):raise ValueError('Component crosses the camera plane.')
    xy=project_pixels(points,matrix)*(size-1)/511
    if np.max(np.abs(xy))>size*8:raise ValueError('Component projects outside bounded image coordinates.')
    mask=np.zeros((size,size),np.uint8)
    cv2.fillConvexPoly(mask,cv2.convexHull(np.rint(xy).astype(np.int32)),1)
    return mask.astype(bool)


def contour_metrics(expected,predicted):
    a=np.asarray(expected,bool);b=np.asarray(predicted,bool)
    if a.shape!=b.shape or a.ndim!=2:raise ValueError('Equal 2D masks required.')
    if min(a.sum(),b.sum())<16:return dict(valid=False,iou=0.,chamfer_pixels=float(a.shape[0]))
    edges=[m&~binary_erosion(m) for m in (a,b)]
    error=np.mean([distance_transform_edt(~edges[1-i])[edges[i]].mean() for i in (0,1)])
    return dict(valid=True,iou=float((a&b).sum()/(a|b).sum()),chamfer_pixels=float(error))


def transform_component(points,parameters):
    points=np.asarray(points,float);parameters=np.asarray(parameters,float)
    if parameters.shape!=(4,) or not np.isfinite(parameters).all() or parameters[3]<=0:raise ValueError('Finite translation and positive uniform scale required.')
    center=points.mean(0)
    return (points-center)*parameters[3]+center+parameters[:3]


def fit_component_contours(points,matrices,masks,training_roles,validation_roles,*,size=256,max_iterations=45):
    """Fit only training silhouettes; validation is read after optimization.

    Convex envelopes cannot recover concavities, surface correspondence or
    component identity. A passed screen is a review hypothesis, never approval.
    """
    points=np.asarray(points,float);training_roles=tuple(training_roles);validation_roles=tuple(validation_roles)
    if len(set(training_roles))<2 or len(training_roles)!=len(set(training_roles)) or not validation_roles or set(training_roles)&set(validation_roles):raise ValueError('Two distinct training views and independent validation required.')
    if any(r not in matrices or r not in masks for r in (*training_roles,*validation_roles)):raise ValueError('Missing component observations.')
    extent=float(np.ptp(points,axis=0).max());limit=extent*.04
    if not np.isfinite(extent) or extent<=0:raise ValueError('Nonzero finite component required.')
    prepared={}
    for role in training_roles:
        mask=cv2.resize(np.asarray(masks[role],np.uint8),(size,size),interpolation=cv2.INTER_NEAREST)>0
        if mask.sum()<16:raise ValueError('Insufficient training mask.')
        prepared[role]=mask
    bounds=[(-limit,limit)]*3+[(.94,1.06)]
    def objective(parameters):
        moved=transform_component(points,parameters);errors=[]
        for role in training_roles:
            predicted=envelope_mask(moved,matrices[role],size)
            errors.append(contour_metrics(prepared[role],predicted)['chamfer_pixels'])
        prior=.02*np.sum((np.r_[parameters[:3]/limit,(parameters[3]-1)/.06])**2)
        return float(np.mean(errors)+prior)
    initial=np.array([0.,0.,0.,1.]);result=minimize(objective,initial,method='Powell',bounds=bounds,options=dict(maxiter=max_iterations,xtol=1e-4,ftol=1e-4))
    # Keep identity if the bounded search is worse; never prefer movement itself.
    parameters=result.x if objective(result.x)<objective(initial) else initial
    moved=transform_component(points,parameters);views={}
    for role in (*training_roles,*validation_roles):
        expected=cv2.resize(np.asarray(masks[role],np.uint8),(size,size),interpolation=cv2.INTER_NEAREST)>0
        values={name:contour_metrics(expected,envelope_mask(p,matrices[role],size)) for name,p in [('before',points),('after',moved)]}
        # Report in original 512-pixel reference units.
        for v in values.values():v['chamfer_pixels']*=511/(size-1)
        views[role]=values
    heldout_gain=all(views[r]['before']['chamfer_pixels']-views[r]['after']['chamfer_pixels']>=max(.5,views[r]['before']['chamfer_pixels']*.05) for r in validation_roles)
    no_regression=all(v['after']['valid'] and v['after']['chamfer_pixels']<=v['before']['chamfer_pixels']+1e-8 and v['after']['iou']>=v['before']['iou']-.002 for v in views.values())
    interior=all(lo+(hi-lo)*.005<p<hi-(hi-lo)*.005 for p,(lo,hi) in zip(parameters,bounds))
    accepted=bool(result.success and heldout_gain and no_regression and interior)
    return moved,dict(accepted=accepted,training_roles=list(training_roles),validation_roles=list(validation_roles),parameters=parameters.tolist(),translation_limit=limit,scale_limits=[.94,1.06],views=views,optimizer_success=bool(result.success),interior_solution=bool(interior),evaluations=int(result.nfev),
        applied_to_final_model=False,limitation='Convex projected envelope and approximate masks; fixed cameras. No concavity, identity, depth ground truth or full visual approval.')
