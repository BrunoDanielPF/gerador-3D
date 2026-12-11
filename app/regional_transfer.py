"""Bounded normal displacement from a regional prior; no topology replacement."""
import numpy as np
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix


def transfer_region(mesh,target,selected,strength):
    selected=np.asarray(selected,bool)
    if selected.shape!=(len(mesh.vertices),) or not selected.any() or strength not in (.25,.5):raise ValueError('A nonempty vertex region and fixed trial strength required.')
    points=np.asarray(mesh.vertices);extent=float(np.ptp(points[selected],axis=0).max());distance,nearest=cKDTree(target.vertices).query(points)
    normals=mesh.vertex_normals;compatible=np.sum(normals*target.vertex_normals[nearest],axis=1)>.3
    use=selected&compatible&(distance<extent*.2);delta=np.asarray(target.vertices)[nearest]-points
    normal_delta=np.sum(delta*normals,axis=1);amount=np.clip(normal_delta,-extent*.03,extent*.03)*strength
    field=normals*amount[:,None];field[~use]=0
    edges=mesh.edges_unique;rows=np.r_[edges[:,0],edges[:,1]];cols=np.r_[edges[:,1],edges[:,0]];degree=np.maximum(np.bincount(rows,minlength=len(points)),1)
    adjacency=coo_matrix((1/degree[rows],(rows,cols)),shape=(len(points),len(points))).tocsr()
    boundary=selected&(np.asarray(adjacency@selected.astype(float))<.999999)
    for _ in range(8):field=(field+adjacency@field)*.5;field[~selected|boundary]=0
    length=np.linalg.norm(field,axis=1);field*=np.minimum(1,extent*.03*strength/np.maximum(length,1e-12))[:,None]
    result=mesh.copy();result.vertices=points+field
    return result,dict(strength=strength,region_vertices=int(selected.sum()),supported_vertices=int(use.sum()),moved_vertices=int((length>1e-10).sum()),maximum_displacement_m=float(np.linalg.norm(field,axis=1).max()),outside_region_exact=bool(np.array_equal(result.vertices[~selected],points[~selected])),topology_preserved=bool(np.array_equal(result.faces,mesh.faces)),limitation='Normal-direction nearest-surface prior with graph smoothing and fixed boundary; region identity remains approximate.')
