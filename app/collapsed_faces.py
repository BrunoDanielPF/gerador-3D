"""Narrow recovery for collapsed index triangles on the game export copy."""
import numpy as np


def closed_reduction_source(source):
    faces=np.asarray(source.faces)
    keep=np.all(np.diff(np.sort(faces,axis=1),axis=1)>0,axis=1)
    if keep.all():
        return source,0
    if not keep.any() or np.any(source.area_faces[~keep]!=0):
        raise ValueError('Faces colapsadas inválidas. Use a exportação fiel para revisão.')
    cleaned=source.copy()
    cleaned.update_faces(keep)
    if (not cleaned.is_watertight or not cleaned.is_winding_consistent
            or not np.array_equal(cleaned.vertices,source.vertices)
            or not np.array_equal(cleaned.faces,faces[keep])):
        raise ValueError('A malha ainda está aberta após excluir faces sem área. Use a exportação fiel.')
    return cleaned,int((~keep).sum())
