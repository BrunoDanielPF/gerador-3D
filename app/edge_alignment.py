"""Texture-independent camera evidence from interior surface boundaries."""
import numpy as np
from scipy.ndimage import binary_erosion, distance_transform_edt, sobel


def interior_edges(values, mask, minimum, quantile=.85):
    values=np.asarray(values,dtype=float)
    if values.ndim==2:values=values[:,:,None]
    interior=binary_erosion(mask,iterations=2,border_value=0)
    magnitude=np.sqrt(sum(np.sum(sobel(values,axis=axis,mode='nearest')**2,axis=2) for axis in (0,1)))
    eligible=magnitude[interior]
    if not len(eligible):return np.zeros(mask.shape,bool)
    threshold=max(minimum,float(np.quantile(eligible,quantile)))
    return interior&(magnitude>=threshold)


class InteriorEdgeEvidence:
    """One-way geometric-edge distance to observed image lines, normalized by size.

    Image stripes need not have geometry, so unmatched image lines are not
    penalized. Empty geometric evidence cannot produce a perfect score.
    """
    def __init__(self,reference):
        reference=np.asarray(reference,dtype=float)
        mask=reference[:,:,3]>.5
        gray=reference[:,:,:3]@np.array([.2126,.7152,.0722])
        self.edges=interior_edges(gray,mask,.12)
        self.available=bool(self.edges.sum()>=8)
        self.distance=distance_transform_edt(~self.edges)/max(mask.shape)

    def score(self,normal_render):
        mask=normal_render[:,:,3]>.5
        edges=interior_edges(normal_render[:,:,:3],mask,.25)
        count=int(edges.sum())
        if not self.available or count<8:return .08,count
        return float(np.minimum(self.distance[edges],.08).mean()),count
