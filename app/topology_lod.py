"""Opt-in candidate for reducing closed geometry before texture baking."""
import numpy as np
import trimesh


def reduce_closed(mesh,count):
    if count<4 or not mesh.is_watertight or not mesh.is_winding_consistent:
        raise ValueError('Expected a closed oriented mesh and a valid budget')
    if len(mesh.faces)<=count:
        return mesh.copy()
    import pymeshlab as ml
    ms=ml.MeshSet()
    ms.add_mesh(ml.Mesh(vertex_matrix=np.array(mesh.vertices),face_matrix=np.array(mesh.faces,dtype=np.int32)))
    ms.meshing_decimation_quadric_edge_collapse(targetfacenum=count,preservetopology=True,
        preservenormal=True,autoclean=True,optimalplacement=True)
    m=ms.current_mesh()
    result=trimesh.Trimesh(m.vertex_matrix().astype('f4'),m.face_matrix(),process=False)
    check=result.copy()
    check.merge_vertices()
    if (len(result.faces)>count or not len(result.faces) or not np.isfinite(result.vertices).all()
            or not check.is_watertight or not check.is_winding_consistent
            or check.body_count!=mesh.body_count or check.euler_number!=mesh.euler_number):
        raise ValueError('Topology or budget changed during constrained reduction')
    return result


def verify_export(source,path,budget):
    """Verify after UV splitting, transforms and float32 glTF serialization."""
    loaded=trimesh.load(path,force='mesh',process=False)
    vertices,indices=np.unique(loaded.vertices,axis=0,return_inverse=True)
    final=trimesh.Trimesh(vertices,indices.reshape(-1)[loaded.faces],process=False)
    if (not len(final.faces) or len(final.faces)>budget or not np.isfinite(vertices).all()
            or not final.is_watertight or not final.is_winding_consistent
            or final.body_count!=source.body_count or final.euler_number!=source.euler_number):
        raise ValueError('O GLB não preservou a topologia. Aumente o orçamento de triângulos ou use a exportação fiel.')
