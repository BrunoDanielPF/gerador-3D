"""Bounded paint estimates on unobserved patches; observed pixels are immutable."""
import numpy as np
from scipy.spatial import cKDTree
from app.local_paint import surface_patches


def calibrated_completion(mesh,points,normals,colors,neural,observed,eligible,face_ids,
                          radius_fraction=.02,strength=.35):
    if not 0<radius_fraction<=.02 or not 0<=strength<=.5:raise ValueError('Completion parameters exceed conservative bounds.')
    points,normals,colors,neural=map(np.asarray,(points,normals,colors,neural))
    observed,eligible=np.asarray(observed,bool),np.asarray(eligible,bool);face_ids=np.asarray(face_ids)
    count=len(points)
    if any(a.shape!=(count,3) for a in (points,normals,colors,neural)) or any(a.shape!=(count,) for a in (observed,eligible,face_ids)):
        raise ValueError('Mismatched surface samples.')
    if not all(np.isfinite(a).all() for a in (points,normals,colors,neural,face_ids)) or np.any(face_ids<0) or np.any(face_ids>=len(mesh.faces)) or np.any(face_ids!=face_ids.astype(int)):
        raise ValueError('Invalid surface samples.')
    if np.any((colors<0)|(colors>1)) or np.any((neural<0)|(neural>1)):raise ValueError('RGB samples must be normalized.')
    eligible=eligible&~observed
    patches=surface_patches(mesh)[face_ids.astype(int)]
    local,hybrid=colors.copy(),colors.copy();filled=np.zeros(count,bool)
    radius=float(mesh.extents.max())*radius_fraction
    for patch in np.unique(patches[eligible]):
        sources=np.flatnonzero((patches==patch)&observed);targets=np.flatnonzero((patches==patch)&eligible)
        if len(sources)<8:continue
        distance,indices=cKDTree(points[sources]).query(points[targets],k=8,distance_upper_bound=radius)
        near=np.all(np.isfinite(distance),axis=1);targets=targets[near];indices=sources[indices[near]]
        if not len(targets):continue
        expected=np.median(colors[indices],axis=1)
        residual=neural[targets]-np.median(neural[indices],axis=1)
        agreement=(np.max(np.ptp(colors[indices],axis=1),axis=1)<=.08)
        agreement&=(np.max(np.ptp(neural[indices],axis=1),axis=1)<=.16)
        agreement&=(np.max(np.abs(residual),axis=1)<=.08)
        agreement&=np.all(np.sum(normals[indices]*normals[targets,None],axis=2)>.95,axis=1)
        selected=targets[agreement]
        local[selected]=expected[agreement]
        hybrid[selected]=np.clip(expected[agreement]+strength*residual[agreement],0,1)
        filled[selected]=True
    return local,hybrid,filled,dict(method='same connected normal/part patch, eight agreeing anchors; neural contributes only bounded local variation',
        applied_texels=int(filled.sum()),eligible_texels=int(eligible.sum()),radius_fraction=radius_fraction,strength=strength,
        observed_unchanged=bool(np.array_equal(colors[observed],hybrid[observed])),
        outside_eligible_unchanged=bool(np.array_equal(colors[~eligible],hybrid[~eligible])),
        limitation='Geometric patches are not semantic materials. Estimates do not recover hidden factual details or fix face duplication.')


def assess_completion(report,surface_metrics,head_metrics):
    heldout=('front_left','front_right','back_left','back_right')
    roles=('front','left','right','back',*heldout);reasons=[]
    if not all(report.get(key) for key in ('observed_pixels_unchanged','protected_pixels_unchanged','outside_eligible_pixels_unchanged','source_unchanged')):
        reasons.append('protection_or_source_failed')
    if report.get('edited_texels',0)<=0:reasons.append('no_change')
    before,after=surface_metrics.get('control',{}),surface_metrics.get('neural',{})
    for role in roles:
        values=[table.get(role,{}).get('rgb_mae',float('nan')) for table in (before,after)]
        if not np.isfinite(values).all() or min(values)<0 or max(values)>1:reasons.append(f'{role}:missing_measurement')
        elif values[1]>values[0]*1.005:reasons.append(f'{role}:regression')
    improvement=None
    if not any('missing_measurement' in r for r in reasons):
        a=np.mean([before[r]['rgb_mae'] for r in heldout]);b=np.mean([after[r]['rgb_mae'] for r in heldout])
        improvement=float(1-b/max(a,1e-9))
        if improvement<.005 or a-b<.0001:reasons.append('insufficient_reserved_gain')
    for role in ('front','left','right','front_left','front_right'):
        old=head_metrics.get('control',{}).get(role,{});new=head_metrics.get('neural',{}).get(role,{})
        if not old.get('valid') or not new.get('valid'):reasons.append(f'{role}:missing_head_evidence');continue
        keys=('rgb_mae','edge_chamfer_pixels','dark_feature_count','reference_dark_feature_count')
        if not all(np.isfinite([m.get(k,float('nan')) for k in keys]).all() for m in (old,new)):
            reasons.append(f'{role}:invalid_head_evidence');continue
        if new['rgb_mae']>old['rgb_mae']*1.002 or new['edge_chamfer_pixels']>old['edge_chamfer_pixels']*1.002:
            reasons.append(f'{role}:head_regression')
        if abs(new['dark_feature_count']-new['reference_dark_feature_count'])>abs(old['dark_feature_count']-old['reference_dark_feature_count']):
            reasons.append(f'{role}:head_features_regressed')
    return dict(accepted=not reasons,reasons=reasons,heldout_roles=list(heldout),reserved_rgb_improvement=improvement,
        applied_to_final_model=False,full_visual_acceptance=False,
        limitation='Known development images and predicted provenance. Preserving prior defects is not proof of correct faces or anatomy.')
