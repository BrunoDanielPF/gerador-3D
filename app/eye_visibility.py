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


def shared_rays(front, matrices, targets, triangles, extent):
    """Rank frontal samples by worst error, then verify both sight lines."""
    y,x=np.where(front[:,:,3]>.5)
    p=front[y,x,:3].astype(float)
    error=np.zeros(len(p))
    for m,xy in zip(matrices,targets,strict=True):
        clip=p@m[:,:3].T+m[:,3]
        uv=clip[:,:2]/np.maximum(clip[:,3:],1e-12)*[1,-1]*256+255.5
        valid=(clip[:,3]>0)&np.all((uv>=-.5)&(uv<511.5),axis=1)
        error=np.maximum(error,np.where(valid,np.linalg.norm(uv-xy,axis=1),np.inf))
    origins=[camera(m) for m in matrices]
    for rank,k in enumerate(np.argsort(error,kind='stable')):
        if not np.isfinite(error[k]):
            break
        if all(gap(triangles,o,p[k])<extent*1e-4 for o in origins):
            return dict(front=[int(x[k]),int(y[k])],worst_px=float(error[k]),skipped=rank)
    raise ValueError('No shared surface')
