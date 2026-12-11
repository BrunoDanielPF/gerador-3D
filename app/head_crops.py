"""Check that regional masks describe a comparable head across views."""
import numpy as np


def connected_upper_surface(mesh,neck_y):
    """Keep a continuous upper component with an open, face-aligned neck cut.

    Unlike projection-mask clipping this never removes isolated face/hat
    patches inside the upper region. It is not an anatomical segmentation.
    """
    if not np.isfinite(neck_y):raise ValueError('Finite neck height required.')
    chosen=mesh.triangles_center[:,1]>=neck_y
    if not chosen.any():raise ValueError('No upper surface at this neck height.')
    clipped=mesh.submesh([chosen],append=True);components=clipped.split(only_watertight=False)
    return max(components,key=lambda m:m.area)


def head_crop_contract(masks,head_relative_area):
    required=('front','left','right');roles=[r for r in ('front','left','back','right') if r in masks]
    if not np.isfinite(head_relative_area) or not 0<head_relative_area<=.35:return dict(accepted=False,reason='Ambiguous head identity.')
    if any(r not in masks for r in required):return dict(accepted=False,reason='Front and both lateral head masks required.')
    extents={}
    for role in roles:
        yy,xx=np.nonzero(np.asarray(masks[role])>128)
        if len(xx)<100:return dict(accepted=False,reason='Insufficient region mask.')
        extents[role]=[int(np.ptp(xx)+1),int(np.ptp(yy)+1)]
    heights=[v[1] for v in extents.values()];ratio=max(heights)/min(heights)
    return dict(accepted=bool(ratio<=1.35),reason='Regional extent consistency passed.' if ratio<=1.35 else 'Inconsistent head extents; possible accessory/face identity mismatch.',roles=roles,extents=extents,height_ratio=ratio,
        limitation='Extent check only, not semantic proof. Missing rear view remains absent; no invented reference.')
