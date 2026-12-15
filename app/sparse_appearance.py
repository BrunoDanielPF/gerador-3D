"""Read a frozen native sparse PBR field for geometry/UV loss diagnostics.

Pixel/voxel convention follows trellis.cpp's VoxSampler (MIT, Piotr Wilkin,
2026). Vectorized interpolation here is independent; no unbounded hole fill.
"""
from pathlib import Path
import numpy as np
import trimesh
from scipy.spatial import cKDTree


def native_to_gltf(points):return np.asarray(points)[:,[0,2,1]]*np.array([1,1,-1])
def gltf_to_native(points):return np.asarray(points)[:,[0,2,1]]*np.array([1,-1,1])


class SparseAppearance:
    def __init__(self,coords,values,resolution):
        self.coords=np.asarray(coords);self.values=np.asarray(values,float);self.resolution=int(resolution)
        if self.coords.ndim!=2 or self.coords.shape[1]!=3 or self.values.shape!=(len(self.coords),6) or not len(self.coords) or not 1<=self.resolution<=2048 or not np.isfinite(self.values).all() or np.any(self.coords!=np.rint(self.coords)) or np.any(self.coords<0) or np.any(self.coords>=self.resolution):raise ValueError('Finite bounded sparse PBR field required.')
        self.coords=self.coords.astype(np.int64);keys=self.keys(self.coords);order=np.argsort(keys);self.sorted_keys=keys[order];self.sorted_values=self.values[order]
        if len(np.unique(keys))!=len(keys):raise ValueError('Duplicate voxel identities.')
        self.tree=None

    def keys(self,coords):
        coords=np.asarray(coords,dtype=np.int64);return (coords[:,0]*self.resolution+coords[:,1])*self.resolution+coords[:,2]

    def sample(self,points,max_nearest_voxels=0):
        points=np.asarray(points,float)
        if points.ndim!=2 or points.shape[1]!=3 or not np.isfinite(points).all() or not 0<=max_nearest_voxels<=3.5:raise ValueError('Finite native points and bounded fallback required.')
        grid=(points+.5)*self.resolution-.5;base=np.floor(grid).astype(np.int64);fraction=grid-base;result=np.zeros((len(points),6));weight=np.zeros(len(points))
        for dx in (0,1):
            for dy in (0,1):
                for dz in (0,1):
                    offset=np.array([dx,dy,dz]);coords=base+offset;inside=np.all((coords>=0)&(coords<self.resolution),axis=1);key=self.keys(coords);index=np.searchsorted(self.sorted_keys,key);safe=np.minimum(index,len(self.sorted_keys)-1);valid=inside&(index<len(self.sorted_keys))&(self.sorted_keys[safe]==key)
                    w=np.prod(np.where(offset,fraction,1-fraction),axis=1)*valid;result+=self.sorted_values[safe]*w[:,None];weight+=w
        interpolated=weight>1e-6;result[interpolated]/=weight[interpolated,None];nearest=np.zeros(len(points),bool)
        if max_nearest_voxels and (~interpolated).any():
            if self.tree is None:self.tree=cKDTree((self.coords+.5)/self.resolution-.5)
            selected=np.flatnonzero(~interpolated);distance,index=self.tree.query(points[selected],distance_upper_bound=max_nearest_voxels/self.resolution);valid=np.isfinite(distance)&(index<len(self.coords));use=selected[valid];result[use]=self.values[index[valid]];nearest[use]=True
        return result,dict(interpolated=interpolated,nearest=nearest,valid=interpolated|nearest,weight=weight)


def read_native_post(path):
    path=Path(path);data=path.read_bytes()
    if len(data)<16:raise ValueError('Incomplete native POST header.')
    vertices,faces,voxels,resolution=np.frombuffer(data,dtype='<i4',count=4).astype(int)
    if not 3<=vertices<=20_000_000 or not 1<=faces<=40_000_000 or not 1<=voxels<=50_000_000 or resolution not in (512,1024,1536):raise ValueError('Unsupported bounded POST dimensions.')
    expected=16+vertices*12+faces*12+voxels*36
    if len(data)!=expected:raise ValueError('Native POST payload size mismatch.')
    offset=16;points=np.frombuffer(data,'<f4',count=vertices*3,offset=offset).reshape(-1,3).copy();offset+=vertices*12;triangles=np.frombuffer(data,'<i4',count=faces*3,offset=offset).reshape(-1,3).copy();offset+=faces*12;coords=np.frombuffer(data,'<i4',count=voxels*3,offset=offset).reshape(-1,3).copy();offset+=voxels*12;values=np.frombuffer(data,'<f4',count=voxels*6,offset=offset).reshape(-1,6).copy()
    if not np.isfinite(points).all() or np.any(triangles<0) or np.any(triangles>=vertices):raise ValueError('Invalid native surface.')
    return trimesh.Trimesh(points,triangles,process=False),SparseAppearance(coords,values,resolution)
