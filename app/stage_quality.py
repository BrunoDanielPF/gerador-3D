"""Paired stage measurements; color residual is not geometry ground truth."""
import numpy as np
from scipy.ndimage import binary_erosion,binary_dilation,distance_transform_edt,maximum_filter


def silhouette_metrics(expected,predicted):
    a=np.asarray(expected,bool);b=np.asarray(predicted,bool)
    if a.shape!=b.shape or a.ndim!=2:raise ValueError('Equal 2D masks required.')
    if not a.any() or not b.any():return dict(valid=False,iou=0.,contour_pixels=None,thin_recall=None,thin_samples=0)
    edges=[m&~binary_erosion(m) for m in (a,b)]
    chamfer=float(np.mean([distance_transform_edt(~edges[1-i])[edges[i]].mean() for i in (0,1)]))
    radius=distance_transform_edt(a)
    # A general narrow-silhouette proxy, not detection of fishing rods/leaves.
    thin=a&(radius<=2.5)&(radius>=maximum_filter(radius,size=3)-1e-8)
    count=int(thin.sum());recall=float(binary_dilation(b)[thin].mean()) if count>=20 else None
    return dict(valid=True,iou=float((a&b).sum()/(a|b).sum()),contour_pixels=chamfer,
        thin_recall=recall,thin_samples=count,reference_pixels=int(a.sum()),rendered_pixels=int(b.sum()))


def geometric_difference(master_positions,positions,master_normals,normals,extent,region_mask=None):
    a=np.asarray(master_positions,float);b=np.asarray(positions,float)
    if a.shape!=b.shape or a.ndim!=3 or a.shape[2]!=4 or not np.isfinite(extent) or extent<=0 or not np.isfinite(a).all() or not np.isfinite(b).all():raise ValueError('Paired finite position passes and positive extent required.')
    if master_normals.shape!=a.shape or normals.shape!=a.shape:raise ValueError('Paired normal passes required.')
    overlap=binary_erosion((a[:,:,3]>.5)&(b[:,:,3]>.5),iterations=2)
    if region_mask is not None:
        if np.asarray(region_mask).shape!=overlap.shape:raise ValueError('Region mask must match render dimensions.')
        overlap&=binary_erosion(np.asarray(region_mask,bool),iterations=2)
    if overlap.sum()<40:return dict(valid=False,pixels=int(overlap.sum()))
    distance=np.linalg.norm(a[:,:,:3]-b[:,:,:3],axis=2)
    # Normal comparison excludes pixels belonging to substantially different
    # surfaces, e.g. silhouette/occlusion transitions.
    stable=overlap&(distance<=extent*.005)
    angle=None
    if stable.any():
        n=master_normals[stable,:3];m=normals[stable,:3]
        dot=np.sum(n*m,axis=1)/np.maximum(np.linalg.norm(n,axis=1)*np.linalg.norm(m,axis=1),1e-9)
        angle=float(np.degrees(np.arccos(np.clip(dot,-1,1))).mean())
    return dict(valid=True,pixels=int(overlap.sum()),mean_distance_m=float(distance[overlap].mean()),
        p95_distance_m=float(np.percentile(distance[overlap],95)),mean_distance_relative=float(distance[overlap].mean()/extent),
        mean_geometric_normal_angle_degrees=angle,normal_comparison_pixels=int(stable.sum()))


def shared_appearance_mask(reference,position_passes,extent):
    """One pixel denominator for all actual LOD colors; no master albedo exists."""
    ref=np.asarray(reference);passes=[np.asarray(x) for x in position_passes]
    if ref.ndim!=3 or ref.shape[2]!=4 or not passes or any(x.shape!=ref.shape for x in passes) or not np.isfinite(extent) or extent<=0:raise ValueError('Reference RGBA and paired LOD positions required.')
    overlap=ref[:,:,3]>.5
    for x in passes:overlap&=x[:,:,3]>.5
    overlap=binary_erosion(overlap,iterations=2)
    stable=overlap.copy()
    for x in passes[1:]:stable&=np.linalg.norm(x[:,:,:3]-passes[0][:,:,:3],axis=2)<=extent*.005
    return stable,dict(shared_interior_pixels=int(overlap.sum()),stable_surface_pixels=int(stable.sum()),
        fraction_of_reference=float(stable.sum()/max(1,(ref[:,:,3]>.5).sum())),surface_tolerance_relative=.005)


def appearance_metrics(reference,rendered,mask):
    ref=np.asarray(reference,float);im=np.asarray(rendered,float);mask=np.asarray(mask,bool)
    if ref.shape!=im.shape or ref.ndim!=3 or ref.shape[2]!=4 or mask.shape!=ref.shape[:2] or not np.isfinite(ref).all() or not np.isfinite(im).all() or np.any((ref<0)|(ref>1)) or np.any((im<0)|(im>1)):raise ValueError('Finite paired RGBA in [0,1] and mask required.')
    if mask.sum()<40:return dict(valid=False,pixels=int(mask.sum()),rgb_mae=None)
    return dict(valid=True,pixels=int(mask.sum()),rgb_mae=float(np.abs(ref[:,:,:3]-im[:,:,:3])[mask].mean()))


def macro_metrics(rows):
    """Equal weight per view; never coerce missing evidence to zero."""
    result={}
    for key in ('iou','contour_pixels','thin_recall','rgb_mae','mean_distance_m','p95_distance_m','mean_geometric_normal_angle_degrees','shade_mae','normal_mapped_shade_mae'):
        values=[r.get(key) for r in rows if r.get('valid',True) and r.get(key) is not None]
        result[key]=float(np.mean(values)) if values else None
        result[key+'_views']=len(values)
    return result
