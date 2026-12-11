"""Regional scalar depth interpolation, preserving the source frontal projection."""
import numpy as np
from scipy.optimize import minimize_scalar
from app.head_projection import project_pixels
from app.surface_anchors import deformation_quality


def fit_ray_depth(point, eye, matrix, observations, extent):
    point=np.asarray(point,float);eye=np.asarray(eye,float);matrix=np.asarray(matrix,float)
    if (point.shape!=(3,) or eye.shape!=(3,) or matrix.shape!=(4,4) or not observations
            or not np.isfinite(np.r_[point,eye,matrix.ravel(),extent]).all() or extent<=0):
        raise ValueError('Finite source point and independent training observations required.')
    if any(o['role'] not in ('left','right') for o in observations):
        raise ValueError('Only lateral training observations may fit depth.')
    depth=float(np.r_[point,1]@matrix[3])
    if depth<=0:raise ValueError('Source must be in front of camera.')
    ray=(point-eye)/depth
    def errors(delta):
        moved=point+ray*delta
        return [float(np.linalg.norm(project_pixels([moved],o['matrix'])[0]-o['pixel'])) for o in observations]
    def objective(delta):return float(np.mean(np.square(errors(delta))))
    bound=extent*.1
    fit=minimize_scalar(objective,bounds=(-bound,bound),method='bounded',options=dict(xatol=extent*1e-7))
    delta=float(fit.x) if fit.fun<objective(0) else 0.
    return dict(depth_delta=delta,point=(point+ray*delta).tolist(),before=errors(0),after=errors(delta),
        bound=bound,at_bound=bool(abs(delta)>=bound*.99),training_roles=[o['role'] for o in observations],
        training_consistent=bool(max(errors(delta))<=4 and abs(delta)<bound*.99),reserved_used=False)


def regional_ray_deform(mesh, matrix, eye, controls, shifts, weights, extent, strength):
    controls=np.asarray(controls,float);shifts=np.asarray(shifts,float);weights=np.asarray(weights,float)
    matrix=np.asarray(matrix,float);eye=np.asarray(eye,float)
    if (controls.ndim!=2 or controls.shape[1]!=3 or not len(controls) or shifts.shape!=(len(controls),)
            or weights.shape!=(len(mesh.vertices),) or np.any((weights<0)|(weights>1))
            or matrix.shape!=(4,4) or eye.shape!=(3,) or strength not in (.25,.5)
            or not np.isfinite(np.r_[controls.ravel(),shifts,weights,matrix.ravel(),eye,extent]).all() or extent<=0):
        raise ValueError('Finite bounded regional controls required.')
    radius=extent*.25
    kernel=np.exp(-np.sum((controls[:,None]-controls[None,:])**2,axis=2)/(2*radius**2))
    coefficients=np.linalg.solve(kernel+np.eye(len(controls))*.001,shifts)
    points=np.asarray(mesh.vertices);depth=np.c_[points,np.ones(len(points))]@matrix[3]
    if np.any(depth<=0) or abs(np.r_[eye,1]@matrix[3])>1e-5:raise ValueError('Matching front camera required.')
    scalar=np.exp(-np.sum((points[:,None]-controls[None,:])**2,axis=2)/(2*radius**2))@coefficients
    delta=(points-eye)*(scalar/depth*weights*strength)[:,None]
    lengths=np.linalg.norm(delta,axis=1)
    delta*=np.minimum(1,extent*.025/np.maximum(lengths,1e-12))[:,None]
    candidate=mesh.copy();candidate.vertices=points+delta
    error=np.linalg.norm(project_pixels(candidate.vertices,matrix)-project_pixels(points,matrix),axis=1)
    return candidate,dict(strength=strength,kernel_condition=float(np.linalg.cond(kernel+.001*np.eye(len(controls)))),
        max_front_vertex_error_pixels=float(error.max()),outside_region_exact=bool(np.array_equal(candidate.vertices[weights==0],points[weights==0])),
        max_displacement_fraction=.025,quality=deformation_quality(mesh,candidate),self_intersection_certified=False)
