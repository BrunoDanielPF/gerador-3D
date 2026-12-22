"""Bounded reference registration for frozen master experiments."""
import numpy as np
from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates


def register(surface, reference):
    surface=np.asarray(surface,bool)
    reference=np.asarray(reference,bool)
    if surface.shape!=reference.shape or surface.ndim!=2:
        raise ValueError('Paired masks required')
    grid=np.indices(surface.shape,dtype=float)
    flow=np.zeros_like(grid)
    if not all(m.any() and not m.all() for m in (surface,reference)):
        return flow
    def signed(m):
        return gaussian_filter(distance_transform_edt(m)-distance_transform_edt(~m),1.)
    a,b=signed(surface),signed(reference)
    grad=np.gradient(b)
    for sigma in (9,7,5,4):
        coords=grid+flow
        residual=a-map_coordinates(b,coords,order=1,mode='nearest')
        direction=np.array([map_coordinates(g,coords,order=1,mode='nearest') for g in grad])
        strength=np.exp(-.5*(a/7)**2)*np.exp(-.5*(residual/14)**2)
        step=direction*strength*np.clip(residual,-6,6)
        flow+=gaussian_filter(step,(0,sigma,sigma))
        flow/=np.maximum(1,np.linalg.norm(flow,axis=0)/10)
    # Avoid folding the sampling grid or accepting a poorer silhouette.
    initial=np.count_nonzero(surface!=reference)
    for _ in range(5):
        dy,dx=np.gradient(flow[0])
        ey,ex=np.gradient(flow[1])
        if np.min((1+dy)*(1+ex)-dx*ey)>.25:
            aligned=map_coordinates(reference,grid+flow,order=0)
            if np.count_nonzero(surface!=aligned)<initial:
                return flow
        flow*=.5
    return np.zeros_like(flow)
