"""Transfer a frozen master's atlas through bounded oriented surface hits."""
import numpy as np
import trimesh
from scipy.ndimage import map_coordinates


class MasterAtlasSampler:
    def __init__(self,master,fallback,max_distance,normal_cosine=.8,*,texel_centers=True):
        if master.visual.kind!='texture' or max_distance<=0 or not 0<normal_cosine<=1:
            raise ValueError('Textured master and bounded transfer required.')
        from trimesh.ray.ray_pyembree import RayMeshIntersector
        self.texel_centers=texel_centers
        self.master=master;self.fallback=fallback;self.distance=float(max_distance);self.normal_cosine=normal_cosine
        self.rays=RayMeshIntersector(master)
        self.texture=np.asarray(master.visual.material.baseColorTexture.convert('RGB'),float)/255

    def sample_surface(self,points,normals):
        points=np.asarray(points,float);normals=np.asarray(normals,float)
        if points.ndim!=2 or points.shape[1]!=3 or normals.shape!=points.shape or not np.isfinite(np.r_[points.ravel(),normals.ravel()]).all():
            raise ValueError('Finite paired points and normals required.')
        normals=normals/np.maximum(np.linalg.norm(normals,axis=1,keepdims=True),1e-12)
        colors=self.fallback.sample_surface(points,normals).copy()
        nearest=np.full(len(points),np.inf);accepted=np.zeros(len(points),bool)
        for sign in (1.,-1.):
            hits,indices,faces=self.rays.intersects_location(points+normals*(sign*self.distance),-sign*normals,multiple_hits=False)
            if not len(hits):continue
            distance=np.linalg.norm(hits-points[indices],axis=1)
            bary=trimesh.triangles.points_to_barycentric(self.master.triangles[faces],hits)
            detail=np.sum(self.master.vertex_normals[self.master.faces[faces]]*bary[:,:,None],axis=1)
            detail/=np.maximum(np.linalg.norm(detail,axis=1,keepdims=True),1e-12)
            valid=(distance<=self.distance)&(distance<nearest[indices])&(np.sum(detail*normals[indices],axis=1)>=self.normal_cosine)
            chosen=indices[valid]
            uv=np.sum(self.master.visual.uv[self.master.faces[faces[valid]]]*bary[valid,:,None],axis=1)
            height,width=self.texture.shape[:2];coordinates=[(1-uv[:,1])*(height-1),uv[:,0]*(width-1)]
            if self.texel_centers:
                coordinates=[(1-uv[:,1])*height-.5,uv[:,0]*width-.5]
            sample=np.column_stack([map_coordinates(self.texture[:,:,c],coordinates,order=1,mode='nearest') for c in range(3)])
            colors[chosen]=sample;nearest[chosen]=distance[valid];accepted[chosen]=True
        self.last_report=dict(texel_centers=self.texel_centers,transferred_fraction=float(accepted.mean()),fallback_fraction=float((~accepted).mean()),
            maximum_distance=self.distance,normal_cosine=self.normal_cosine,
            limitation='Distance and normal agreement only; nearby components are not semantically identified. Fallback uses baseline observations.')
        self.last_diagnostics={'master-transfer':np.where(accepted[:,None],[.12,.7,.35],[1,.2,.15])}
        return colors
