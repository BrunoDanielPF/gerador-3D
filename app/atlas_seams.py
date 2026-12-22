"""Local view selection on connected UV neighborhoods of a frozen atlas."""
import numpy as np


def choose_sources(pos, normals, colors, weights, extent, penalty=.45):
    mask=pos[...,3]>.5
    if colors.shape!=weights.shape+(3,) or len(weights)!=mask.sum():
        raise ValueError('Expected observations for every occupied texel')
    labels=np.argmax(weights,axis=1)
    best=weights.max(axis=1)
    eligible=(weights>np.maximum(.002,best[:,None]*.25))
    disputed=eligible.sum(axis=1)>1
    ids=np.full(mask.shape,-1,int)
    ids[mask]=np.arange(len(best))
    y,x=np.where(mask)
    p=pos[mask,:3]
    adjacency=[]
    for dy,dx in ((0,1),(1,0),(0,-1),(-1,0)):
        other=np.roll(ids,(dy,dx),axis=(0,1))[mask]
        valid=(other>=0)&(best>.0001)&(best[other]>.0001)
        valid&=(y-dy>=0)&(y-dy<mask.shape[0])&(x-dx>=0)&(x-dx<mask.shape[1])
        valid&=(np.linalg.norm(p-p[other],axis=1)<extent*.006)
        valid&=(np.sum(normals*normals[other],axis=1)>.85)
        adjacency.append(np.where(valid,other,-1))
    neighbors=np.stack(adjacency,axis=1)
    original=labels.copy()
    # Alternating independent sets prevent simultaneous swaps.
    for _ in range(4):
        changes=0
        for parity in (0,1):
            rows=np.flatnonzero(disputed&((x+y)%2==parity))
            adjacent=neighbors[rows]
            other=labels[adjacent]
            boundary=np.any((adjacent>=0)&(other!=labels[rows,None]),axis=1)
            rows,adjacent,other=rows[boundary],adjacent[boundary],other[boundary]
            costs=1-weights[rows]/best[rows,None]
            for index in range(weights.shape[1]):
                jump=np.abs(colors[rows,index,None,:]-colors[adjacent,other]).mean(axis=2)
                costs[:,index]+=penalty*np.sum((adjacent>=0)&(other!=index),axis=1)*.04
                costs[:,index]+=penalty*np.sum(np.where((adjacent>=0)&(other!=index),jump,0),axis=1)
            chosen=np.argmin(np.where(eligible[rows],costs,np.inf),axis=1)
            changes+=int((labels[rows]!=chosen).sum())
            labels[rows]=chosen
        if not changes:
            break
    def stats(which):
        a,b=np.where(neighbors[:,:2]>=0)
        c=neighbors[a,b]
        jumps=np.abs(colors[a,which[a]]-colors[c,which[c]]).mean(axis=1)
        seam=which[a]!=which[c]
        return dict(boundaries=int(seam.sum()),strong=int((seam&(jumps>.18)).sum()),
                    strong_all=int((jumps>.18).sum()))
    return labels,dict(changed=int((original!=labels).sum()),overlap=int(disputed.sum()),
                       before=stats(original),after=stats(labels))
