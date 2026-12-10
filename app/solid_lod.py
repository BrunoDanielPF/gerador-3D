"""Closed-body reduction shared by structural refinements."""
import numpy as np
import trimesh


def closed_body_lod(body,budget,reducer=None):
    """Validate export-precision closure, including exactly coincident vertices.

    Solid kernels can retain distinct vertices touching on one edge. Retry a
    slightly smaller reduction budget. Exactly touching topological fans may
    separate inward by at most 0.000005 of the model extent; no hole filling.
    """
    import manifold3d as md
    if budget<4 or not body.is_watertight or not body.is_winding_consistent:
        raise ValueError('Closed oriented source required for a body LOD.')
    for attempt in range(8):
        target=budget-attempt*2
        if target<4:break
        reduced=reducer(body,target) if reducer else (body.simplify_quadric_decimation(face_count=target) if len(body.faces)>target else body.copy())
        vertices=np.asarray(reduced.vertices,dtype='float32');faces=np.asarray(reduced.faces,dtype='uint32')
        quantization=float(np.max(np.abs(np.asarray(reduced.vertices)-vertices)))
        if quantization>max(1e-8,float(body.extents.max())*1e-6):
            raise ValueError('Export quantization exceeds the local geometry tolerance.')
        solid=md.Manifold(md.Mesh(vertices,faces))
        if str(solid.status())!='Error.NoError' or solid.num_tri()==0:
            raise ValueError('LOD solid validation failed; no speculative hole repair.')
        output=solid.to_mesh()
        raw=np.asarray(output.vert_properties[:,:3],dtype=float)
        indexed=trimesh.Trimesh(raw,output.tri_verts,process=False)
        vertices,remap,counts=np.unique(raw,axis=0,return_inverse=True,return_counts=True)
        result=trimesh.Trimesh(vertices,remap[output.tri_verts],process=False)
        displacement=0.;separated=0
        if not result.is_watertight and indexed.is_watertight:
            # The kernel can preserve separate fans with coincident coordinates.
            # Keep their connectivity and move only these singular contacts inward.
            edited=raw.copy();epsilon=float(body.extents.max())*2e-6
            for group in np.flatnonzero(counts>1):
                ids=np.flatnonzero(remap==group)
                for rank,index in enumerate(ids):
                    edited[index]-=indexed.vertex_normals[index]*epsilon*(1+rank/max(1,len(ids)))
                separated+=len(ids)
            displacement=float(np.linalg.norm(edited-raw,axis=1).max())
            if displacement>float(body.extents.max())*5e-6:raise ValueError('Singular contact separation exceeds local tolerance.')
            vertices,remap=np.unique(edited.astype('float32'),axis=0,return_inverse=True)
            result=trimesh.Trimesh(vertices,remap[output.tri_verts],process=False)
        if result.is_watertight and result.is_winding_consistent and len(result.faces)<=budget:
            return result,dict(method='quadric reduction + solid and exact-position topology validation at float32 export precision',
                detail_protection=reducer.report if reducer else None,
                before_closed=bool(reduced.is_watertight),after_closed=True,before_triangles=len(reduced.faces),after_triangles=len(result.faces),
                maximum_export_quantization=quantization,reduction_attempts=attempt+1,separated_contact_vertices=separated,maximum_contact_displacement=displacement)
    raise ValueError('LOD exact-position closure failed; no speculative hole repair.')
