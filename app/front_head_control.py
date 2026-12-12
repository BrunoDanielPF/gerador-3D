"""Continuous upper components supported by reference masks, without per-face mask cuts."""
import numpy as np
import trimesh
from app.head_projection import project_pixels


def supported_upper_region(mesh,neck,matrices,masks):
    if not np.isfinite(neck) or 'front' not in masks:raise ValueError('Neck plane and frontal region evidence required.')
    chosen=mesh.triangles_center[:,1]>=neck
    if not chosen.any():raise ValueError('No upper surface.')
    upper=mesh.submesh([chosen],append=True);parts=upper.split(only_watertight=False);kept=[];records=[]
    for part in parts:
        if len(part.faces)<4:continue
        center=np.average(part.triangles_center,axis=0,weights=part.area_faces)
        votes=[]
        for role in ('front','left','right'):
            if role not in masks:continue
            pixel=project_pixels([center],matrices[role])[0];x,y=np.rint(pixel).astype(int)
            if 0<=x<512 and 0<=y<512 and masks[role][y,x]>128:votes.append(role)
        accepted='front' in votes and any(r in votes for r in ('left','right'))
        records.append(dict(faces=len(part.faces),center=center.tolist(),support_roles=votes,accepted=accepted))
        if accepted:kept.append(part)
    if not kept:raise ValueError('No continuous upper component has frontal and lateral support.')
    return trimesh.util.concatenate(kept),dict(neck_y=float(neck),components=records,
        accepted_components=len(kept),method='Whole upper components with centroid support; no interior clipping by projected masks.',
        limitation='A region hypothesis, not anatomical truth. Neck is an open face-aligned cut; this control is not a closed replacement body.')
