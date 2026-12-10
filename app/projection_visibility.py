"""First-hit visibility for painting close or overlapping surfaces."""
import numpy as np


class FirstHitVisibility:
    def __init__(self,mesh):
        from trimesh.ray.ray_pyembree import RayMeshIntersector
        self.intersector=RayMeshIntersector(mesh)
        self.tolerance=max(float(mesh.extents.max())*1e-5,1e-9)

    def visible(self,points,eye,chunk_size=32768):
        points=np.asarray(points,dtype=float);eye=np.asarray(eye,dtype=float)
        result=np.zeros(len(points),bool)
        for start in range(0,len(points),chunk_size):
            target=points[start:start+chunk_size];delta=target-eye
            distances=np.linalg.norm(delta,axis=1)
            direction=delta/np.maximum(distances[:,None],1e-12)
            hits,indices,_=self.intersector.intersects_location(np.broadcast_to(eye,target.shape).copy(),direction,multiple_hits=False)
            first=np.linalg.norm(hits-eye,axis=1)
            result[start+indices]=np.abs(first-distances[indices])<=self.tolerance
        return result
