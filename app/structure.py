"""Explicit mechanical constraints for a vehicle; no automatic semantic detection."""
import numpy as np
import trimesh
from scipy.optimize import least_squares

def project_points(points,matrix,size):
    clip=np.column_stack([points,np.ones(len(points))])@matrix.T
    ndc=clip[:,:2]/clip[:,3:4]
    return (ndc*np.array([.5,-.5])+.5)*(size-1)

def wheel_ring(parameters,rear=False,side=1,sections=64):
    track,front,back,height,radius,width=parameters
    theta=np.arange(sections)*2*np.pi/sections
    return np.column_stack([np.full(sections,side*(track+width/2)),height+radius*np.sin(theta),
                            (back if rear else front)+radius*np.cos(theta)])

def fit_wheels(matrix,size,targets):
    """Fit circular wheels on two symmetric axles to annotated near-side bounds.

    Targets contain [center_x,center_y,half_width,half_height] in prepared-image pixels.
    A single view cannot determine track, depth and size uniquely. Width is fixed;
    the bounded fit supplies a plausible hypothesis, not measured 3D positions.
    """
    width=.18
    def residual(p):
        params=[*p,width];values=[]
        for rear,target in zip((False,True),targets):
            ring=project_points(wheel_ring(params,rear),matrix,size)
            center=project_points([[params[0]+width/2,params[3],params[2] if rear else params[1]]],matrix,size)[0]
            values.extend((center-target[:2])/size)
            values.extend(((ring.max(axis=0)-ring.min(axis=0))/2-target[2:])/size)
        return values
    result=least_squares(residual,[.65,.57,-.60,.29,.29],
                         bounds=([.4,.15,-.95,.14,.17],[.9,.95,-.15,.5,.44]),max_nfev=400)
    parameters=np.r_[result.x,width]
    return parameters,{'rms_pixels':float(np.sqrt(np.mean(np.square(result.fun)))*size),
                       'parameters':parameters.tolist(),'width_fixed_m':width,
                       'assumption':'equal circular radii, symmetric axles; hidden positions inferred',
                       'targets':np.asarray(targets).tolist()}

def regular_wheel(parameters,rear=False,side=1,sections=32):
    track,front,back,height,radius,width=parameters
    wheel=trimesh.creation.cylinder(radius=radius,height=width,sections=sections)
    wheel.apply_transform(trimesh.transformations.rotation_matrix(np.pi/2,[0,1,0]))
    wheel.apply_translation([side*track,height,back if rear else front])
    wheel.visual.vertex_colors=[62,44,39,255]
    return wheel
