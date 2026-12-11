"""Bounded depth hypotheses along camera rays; frontal vertex projection stays fixed."""
import numpy as np
from app.head_projection import project_pixels
from app.surface_anchors import deformation_quality


def area_depth_span(mesh,matrix):
    matrix=np.asarray(matrix,float)
    if matrix.shape!=(4,4) or not np.isfinite(matrix).all():raise ValueError('Finite projection required.')
    depth=np.c_[mesh.triangles_center,np.ones(len(mesh.faces))]@matrix[3];weights=np.asarray(mesh.area_faces)
    valid=np.isfinite(depth)&np.isfinite(weights)&(weights>1e-14)&(depth>1e-6)
    if valid.sum()<4:raise ValueError('Visible finite surface samples required.')
    order=np.argsort(depth[valid]);values=depth[valid][order];weights=weights[valid][order];cdf=(np.cumsum(weights)-weights*.5)/weights.sum();low,high=np.interp([.05,.95],cdf,values)
    if high-low<1e-7:raise ValueError('Insufficient depth extent.')
    return dict(low=float(low),high=float(high),span=float(high-low),surface_area_weighted=True,quantiles=[.05,.95])


def transfer_depth(mesh,matrix,eye,factor,strength):
    matrix=np.asarray(matrix,float);eye=np.asarray(eye,float)
    if matrix.shape!=(4,4) or eye.shape!=(3,) or not np.isfinite(np.r_[matrix.ravel(),eye,factor,strength]).all() or not .75<=factor<=1.5 or strength not in (.25,.5):raise ValueError('Bounded depth transfer configuration required.')
    if abs(np.r_[eye,1]@matrix[3])>1e-5:raise ValueError('Camera eye and projection do not agree.')
    points=np.asarray(mesh.vertices);extent=float(mesh.extents.max());depth=np.c_[points,np.ones(len(points))]@matrix[3]
    if extent<=1e-7 or np.any(depth<=1e-6):raise ValueError('Master must stay in front of the camera.')
    center_depth=float(np.r_[mesh.bounds.mean(0),1]@matrix[3]);height=(points[:,1]-mesh.bounds[0,1])/extent
    t=np.clip((height-.03)/.12,0,1);weights=t*t*(3-2*t)
    new_depth=depth+strength*(factor-1)*(depth-center_depth)*weights
    delta=(points-eye)*(new_depth/depth-1)[:,None];length=np.linalg.norm(delta,axis=1);delta*=np.minimum(1,extent*.05/np.maximum(length,1e-12))[:,None]
    candidate=mesh.copy();candidate.vertices=points+delta
    error=np.linalg.norm(project_pixels(candidate.vertices,matrix)-project_pixels(points,matrix),axis=1)
    quality=deformation_quality(mesh,candidate)
    return candidate,dict(factor=float(factor),strength=strength,maximum_displacement=float(np.linalg.norm(delta,axis=1).max()),displacement_limit=extent*.05,
        maximum_frontal_vertex_error_pixels=float(error.max()),protected_ground_vertices=int((weights==0).sum()),ground_band_exact=bool(np.array_equal(candidate.vertices[weights==0],points[weights==0])),
        quality=quality,self_intersection_certified=False,limitation='Frontal projected vertices remain fixed; this is not a guarantee of surface visibility, texture identity or physical depth correctness.')
