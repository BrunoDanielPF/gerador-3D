"""Observed-only source reassignment, with existing artwork protected by caller."""
import numpy as np


def needs_head_protection(settings):
    """Honor requested regional analysis; stale detections do not identify a head."""
    return bool(settings.get('segmented_head'))


def coherent_oblique_sources(base,colors,weights,source_art,patches,new_sources):
    base=np.asarray(base,float);colors=np.asarray(colors,float);weights=np.asarray(weights,float);art=np.asarray(source_art,bool);patches=np.asarray(patches)
    if base.ndim!=2 or base.shape[1]!=3 or colors.ndim!=3 or colors.shape[1:]!=base.shape or weights.shape!=colors.shape[:2] or art.shape!=weights.shape or patches.shape!=(len(base),):raise ValueError('Mismatched paint evidence.')
    if not np.isfinite(colors).all() or not np.isfinite(base).all() or not np.isfinite(weights).all() or np.any(weights<0) or np.any((colors<0)|(colors>1)) or np.any((base<0)|(base>1)):raise ValueError('Invalid color/visibility evidence.')
    if not new_sources or any(not 0<=i<len(colors) for i in new_sources):raise ValueError('New source indices required.')
    visible=(weights>.002)&~art
    compatible=visible&(np.max(np.abs(colors-base[None]),axis=2)<=.12)
    support=compatible.sum(0)>=2
    low=np.min(np.where(compatible[:,:,None],colors,1),axis=0);high=np.max(np.where(compatible[:,:,None],colors,0),axis=0)
    support&=np.max(high-low,axis=1)<=.12
    selected=np.full(len(base),-1,int)
    for patch in np.unique(patches[support]):
        scope=support&(patches==patch);score=(weights[:,scope]*compatible[:,scope]).sum(1);winner=int(np.argmax(score))
        if winner not in new_sources:continue
        selected[scope&compatible[winner]]=winner
    output=base.copy();ids=np.flatnonzero(selected>=0);output[ids]=base[ids]*.5+colors[selected[ids],ids]*.5
    return output,selected>=0,dict(supported_samples=int(support.sum()),selected_samples=len(ids),new_sources=list(new_sources),maximum_per_channel_change=.06,estimated_colors=False)


def screen_paint(before,after,heldout,edited,protected_unchanged):
    if edited<=0 or not protected_unchanged or not heldout or any(r not in before or r not in after for r in heldout):return dict(accepted=False,reason='Real edits, preservation and reserved views required.')
    base=float(np.mean([before[r] for r in heldout]));gain=base-float(np.mean([after[r] for r in heldout]));stable=all(after[r]<=before[r]*1.01+1e-9 for r in before)
    return dict(accepted=bool(gain>=max(.0002,base*.005) and stable),reserved_absolute_gain=gain,reserved_relative_gain=gain/max(base,1e-9),all_views_stable=bool(stable),global_promotion=False,reason='Experimental screen only; no automatic promotion.')
