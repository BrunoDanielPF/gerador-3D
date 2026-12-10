"""Geometry-only thin-region weights for topology-preserving reduction."""
import numpy as np
import trimesh


class ThicknessReducer:
    def __init__(self,source,weighted=True):
        if not source.is_watertight or not source.is_winding_consistent:
            raise ValueError('Thin-part protection requires a closed oriented source.')
        from trimesh.ray.ray_pyembree import RayMeshIntersector
        self.weighted=weighted
        extent=float(source.extents.max());epsilon=extent*1e-5
        # Face centers avoid ambiguous inward directions at sharp CAD corners.
        normals=source.face_normals;centers=source.triangles_center
        hits,indices,faces=RayMeshIntersector(source).intersects_location(centers-normals*epsilon,-normals,multiple_hits=False)
        distance=np.linalg.norm(hits-centers[indices],axis=1)
        valid=(distance>epsilon*4)&(np.sum(source.face_normals[faces]*normals[indices],axis=1)<-.1)
        face_thickness=np.full(len(source.faces),extent);face_thickness[indices[valid]]=distance[valid]
        self.thickness=np.full(len(source.vertices),extent)
        np.minimum.at(self.thickness,np.asarray(source.faces).reshape(-1),np.repeat(face_thickness,3))
        self.weights=np.clip((extent*.04/np.maximum(self.thickness,epsilon*4))**2,1,64) if weighted else np.ones(len(source.vertices))
        self.report=dict(method='bounded inverse thickness weights + topology/normal constrained quadrics',
                         weighted=weighted,valid_ray_fraction=float(valid.sum()/len(normals)),
                         thickness_measurement='face-center inward chords; minimum incident chord per vertex',
                         thin_vertex_fraction=float((self.thickness<extent*.025).mean()),
                         maximum_weight=float(self.weights.max()),
                         limitation='Inward ray chords approximate local thickness; they do not identify semantic parts or recover missing geometry.')

    def __call__(self,source,target):
        import pymeshlab
        if len(source.vertices)!=len(self.weights):raise ValueError('Reducer weights belong to a different source.')
        if len(source.faces)<=target:return source.copy()
        meshes=pymeshlab.MeshSet()
        meshes.add_mesh(pymeshlab.Mesh(vertex_matrix=np.asarray(source.vertices),face_matrix=np.asarray(source.faces,dtype=np.int32),v_scalar_array=self.weights))
        meshes.meshing_decimation_quadric_edge_collapse(targetfacenum=int(target),qualitythr=.3,
            preserveboundary=True,preservetopology=True,preservenormal=True,qualityweight=self.weighted,autoclean=True)
        result=meshes.current_mesh()
        return trimesh.Trimesh(result.vertex_matrix(),result.face_matrix(),process=False)
