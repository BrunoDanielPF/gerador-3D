"""Conditional two-view consistency, independent of mesh and texture."""
import numpy as np


def audit_pair(front_matrix, front_eye, side_matrix, front_pixel, side_pixel, uncertainty=2.):
    front=np.asarray(front_matrix,float);side=np.asarray(side_matrix,float);eye=np.asarray(front_eye,float)
    a=np.asarray(front_pixel,float);b=np.asarray(side_pixel,float)
    if (front.shape!=(4,4) or side.shape!=(4,4) or eye.shape!=(3,) or a.shape!=(2,) or b.shape!=(2,)
            or not np.isfinite(np.r_[front.ravel(),side.ravel(),eye,a,b,uncertainty]).all()
            or not 0<=uncertainty<=4 or np.any(np.r_[a,b]<0) or np.any(np.r_[a,b]>511)):
        raise ValueError('Finite cameras and 512px observations required.')
    if np.linalg.norm((front@np.r_[eye,1])[[0,1,3]])>1e-5:
        raise ValueError('Eye and frontal camera disagree.')
    inverse=np.linalg.inv(front)
    pixel_transform=np.array([[255.5,0,255.5],[0,-255.5,255.5],[0,0,1.]])
    projection=pixel_transform@side[[0,1,3]]
    epipole=projection@np.r_[eye,1]
    def line(pixel):
        world=inverse@np.array([2*pixel[0]/511-1,1-2*pixel[1]/511,0,1])
        return np.cross(epipole,projection@world)
    nominal=line(a);norm=np.linalg.norm(nominal[:2])
    if norm<1e-10:raise ValueError('Degenerate two-view baseline.')
    offsets=[np.array([x,y]) for x in (-uncertainty,uncertainty) for y in (-uncertainty,uncertainty)]
    lines=[line(a+offset) for offset in offsets]
    values=np.array([l@np.r_[b+offset,1] for l in lines for offset in offsets])
    # The epipolar constraint is multilinear in the four image coordinates.
    # Its extrema on axis-aligned uncertainty boxes occur at their corners.
    # A same-sign interval therefore rules out even an arbitrary free 3D point.
    conflict=bool(values.min()>0 or values.max()<0)
    gap=min(abs(values.min()),abs(values.max())) if conflict else 0.
    conservative=gap/max(np.linalg.norm(l[:2]) for l in lines)
    return dict(nominal_distance_pixels=float(abs(nominal@np.r_[b,1])/norm),
        normalized_epipolar_line=(nominal/norm).tolist(),uncertainty_box_radius_pixels=uncertainty,
        uncertainty_boxes_conflict=conflict,conservative_remaining_gap_pixels=float(conservative),
        geometry_independent=True,texture_independent=True,
        limitation='Conditional on supplied cameras and landmark identities. Passing is necessary, not sufficient, for a valid visible 3D correspondence.')
