import numpy as np


def pixel(m,p):
    clip=m@np.r_[p,1.]
    return clip[:2]/clip[3]*[1,-1]*256+255.5


def camera(m):
    return np.linalg.solve(m[[0,1,3],:3],-m[[0,1,3],3])


def gap(tris, origin, target):
    # Moller-Trumbore, two-sided; positive distance to any earlier hit.
    a,b,c=tris.transpose(1,0,2)
    direction=target-origin
    length=np.linalg.norm(direction)
    d=direction/length
    e=b-a
    f=c-a
    h=np.cross(d,f)
    dot=lambda x,y:np.sum(x*y,axis=1)
    det=dot(e,h)
    inv=np.divide(1.,det,out=np.zeros_like(det),where=abs(det)>1e-13)
    s=origin-a
    u=inv*dot(s,h)
    q=np.cross(s,e)
    v=inv*dot(q,d)
    t=inv*dot(q,f)
    hits=t[(u>=-1e-9)&(v>=-1e-9)&(u+v<=1+1e-9)&(t>0)]
    if not len(hits) or hits.min()>length+1e-4*np.ptp(tris.reshape(-1,3),axis=0).max():
        raise ValueError('Target is not on the mesh')
    return max(0.,length-hits.min())
