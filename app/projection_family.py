"""Conditional correspondence audit for perspective and parallel cameras."""
import numpy as np


def parallel_camera(angle):
    theta=np.radians(angle);matrix=np.eye(4)
    matrix[0]=[np.cos(theta),0,-np.sin(theta),0]
    matrix[1]=[0,1,0,0]
    matrix[2]=[-.1*np.sin(theta),0,-.1*np.cos(theta),0]
    return matrix


def pair_constraint(first,second,a,b,uncertainty=2.):
    first=np.asarray(first,float);second=np.asarray(second,float);a=np.asarray(a,float);b=np.asarray(b,float)
    if (first.shape!=(4,4) or second.shape!=(4,4) or a.shape!=(2,) or b.shape!=(2,)
            or not np.isfinite(np.r_[first.ravel(),second.ravel(),a,b,uncertainty]).all()
            or not 0<=uncertainty<=4 or np.any(np.r_[a,b]<0) or np.any(np.r_[a,b]>511)):
        raise ValueError('Finite cameras, reference pixels and bounded uncertainty required.')
    pixel=np.array([[255.5,0,255.5],[0,-255.5,255.5],[0,0,1.]])
    p=pixel@first[[0,1,3]];q=pixel@second[[0,1,3]]
    if min(np.linalg.matrix_rank(p),np.linalg.matrix_rank(q))<3:raise ValueError('Full-rank image projections required.')
    _,_,vectors=np.linalg.svd(p);center=vectors[-1];epipole=q@center
    x,y,z=epipole;cross=np.array([[0,-z,y],[z,0,-x],[-y,x,0]])
    fundamental=cross@q@np.linalg.pinv(p)
    if np.linalg.norm(fundamental)<1e-10:raise ValueError('Independent camera baseline required.')
    line=fundamental@np.r_[a,1];norm=np.linalg.norm(line[:2])
    if norm<1e-10:raise ValueError('Degenerate point/camera pair.')
    offsets=[np.array([x,y]) for x in (-uncertainty,uncertainty) for y in (-uncertainty,uncertainty)]
    lines=[fundamental@np.r_[a+d,1] for d in offsets]
    values=np.array([l@np.r_[b+d,1] for l in lines for d in offsets]);maximum_norm=max(np.linalg.norm(l[:2]) for l in lines)
    epsilon=maximum_norm*1e-8;conflict=bool(values.min()>epsilon or values.max()<-epsilon)
    gap=min(abs(values.min()),abs(values.max()))/maximum_norm if conflict else 0.
    return dict(nominal_gap_pixels=float(abs(line@np.r_[b,1])/norm),uncertainty_boxes_conflict=conflict,
        conservative_remaining_gap_pixels=float(gap),numerical_tolerance_pixels=1e-8,
        limitation='Pairwise compatibility is necessary, not sufficient, for a shared visible 3D feature. Projection family, framing and identity are assumptions.')
