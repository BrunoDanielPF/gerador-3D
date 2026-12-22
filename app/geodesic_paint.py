"""Geodesic paint completion on an edge-connected triangle graph."""
import numpy as np
import trimesh
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra


def complete(mesh, face_ids, observed, colors, radius=.035, *, validate=False):
    face_ids=np.asarray(face_ids)
    observed=np.asarray(observed,bool)
    colors=np.asarray(colors,float)
    n=len(mesh.faces)
    if (face_ids.shape!=observed.shape or observed.ndim!=1 or colors.shape!=(len(observed),3)
            or face_ids.dtype.kind not in 'iu' or np.any((face_ids<0)|(face_ids>=n))
            or not np.isfinite(colors).all() or not 0<radius<=.1):
        raise ValueError('Invalid paint samples')
    # Weld duplicate UV vertices for adjacency only. Require a shared edge.
    verts,remap=np.unique(mesh.vertices,axis=0,return_inverse=True)
    surface=trimesh.Trimesh(verts,remap.reshape(-1)[mesh.faces],process=False)
    part=np.asarray(mesh.vertex_attributes.get('_PART_ID',np.zeros(len(mesh.vertices)))).reshape(-1)
    if len(part)!=len(mesh.vertices) or np.any(np.ptp(part[mesh.faces],axis=1)>0):
        raise ValueError('Ambiguous part identity')
    parts=part[mesh.faces[:,0]]
    a,b=surface.face_adjacency.T
    normals=surface.face_normals
    cosine=(normals[a]*normals[b]).sum(axis=1).clip(-1,1)
    allowed=(parts[a]==parts[b])&(cosine>.78)
    a,b=a[allowed],b[allowed]
    extent=mesh.extents.max()
    centers=surface.triangles_center
    cost=np.linalg.norm(centers[a]-centers[b],axis=1)/extent*(1+10*(1-cosine[allowed]))
    counts=np.bincount(face_ids[observed],minlength=n)
    sources=np.flatnonzero(counts)
    result=colors.copy()
    if not len(sources):
        return result, np.zeros_like(observed)
    sums=np.zeros((n,3))
    np.add.at(sums,face_ids[observed],colors[observed])
    means=sums/np.maximum(counts[:,None],1)
    graph=coo_matrix((cost,(a,b)),shape=(n,n)).tocsr()
    dist,_,origin=dijkstra(graph,directed=False,indices=sources,min_only=True,limit=radius,
                           return_predecessors=True)
    reachable=np.isfinite(dist)
    usable=np.flatnonzero(reachable)
    reachable[usable]&=(normals[usable]*normals[origin[usable]]).sum(axis=1)>.65
    active=reachable&(counts==0)
    means[active]=means[origin[active]]
    links=reachable[a]&reachable[b]
    graph=coo_matrix((1/np.maximum(cost[links],1e-6),(a[links],b[links])),shape=(n,n)).tocsr()
    graph=graph+graph.T
    degree=np.asarray(graph.sum(axis=1)).ravel()
    update=active&(degree>0)
    operator=graph[update].multiply(1/degree[update,None]).tocsr()
    for _ in range(12):
        means[update]=operator@means
    filled=(~observed)&reachable[face_ids]
    if validate and filled.any():
        # Withhold complete faces bordering holes. No validation diagonal is used.
        missing=np.bincount(face_ids[~observed],minlength=n)>0
        border=missing.copy()
        border[a[missing[b]]]=True
        border[b[missing[a]]]=True
        held=border[face_ids]&observed
        estimate,ok=complete(mesh,face_ids,observed&~held,colors,radius)
        test=held&ok
        fallback=np.median(colors[~observed],axis=0)
        margin=np.abs(colors[test]-fallback).mean(1)-np.abs(colors[test]-estimate[test]).mean(1)
        evidence=np.bincount(face_ids[test],weights=margin,minlength=n)
        samples=np.bincount(face_ids[test],minlength=n)
        trusted=(samples>0)&(evidence>.04*samples)
        filled&=trusted[origin[face_ids].clip(min=0)]
    result[filled]=means[face_ids[filled]]
    return result,filled
