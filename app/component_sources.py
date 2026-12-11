"""Select one observed paint source per geometric/component patch.

The cylinder and image masks remain hypotheses, never ground-truth materials.
"""
import numpy as np


def assess_component_repair(report,surface_metrics,regional_metrics):
    """Require a material held-out gain without sacrificing other views."""
    reasons=[];gains={}
    if report.get('edited_texels',0)<=0:reasons.append('No paint changed.')
    if not all(report.get(k) is True for k in ('protected_pixels_unchanged','unobserved_pixels_unchanged','source_unchanged')):
        reasons.append('Preservation checks are missing or failed.')
    roles=report.get('validation_roles',[])
    if not roles or set(roles)&set(report.get('conditioning_views',[])):reasons.append('Independent validation views are required.')
    for role in roles:
        a=regional_metrics.get('control',{}).get(role);b=regional_metrics.get('neural',{}).get(role)
        if not a or not b or min(a.get('pixels',0),b.get('pixels',0))<100:
            reasons.append(f'{role}: missing regional evidence.');continue
        if not np.isfinite([a['rgb_mae'],b['rgb_mae']]).all():
            reasons.append(f'{role}: invalid regional metric.');continue
        gain=a['rgb_mae']-b['rgb_mae'];gains[role]=gain
        if gain<max(.001,a['rgb_mae']*.02):reasons.append(f'{role}: regional gain below 2% and 0.001 absolute.')
    if set(surface_metrics.get('control',{}))!=set(surface_metrics.get('neural',{})) or len(surface_metrics.get('control',{}))<8:
        reasons.append('Eight paired views are required.')
    for role,a in surface_metrics.get('control',{}).items():
        b=surface_metrics.get('neural',{}).get(role)
        if not b or not np.isfinite([a['rgb_mae'],b['rgb_mae']]).all() or b['rgb_mae']>a['rgb_mae']*1.01+1e-9:reasons.append(f'{role}: invalid metric or whole-view regression above 1%.')
    return dict(accepted=not reasons,reasons=reasons,regional_absolute_gains=gains,
                limitation='RGB screen on fixed projections, not semantic verification or final visual acceptance.')


def infer_patch_components(weights,classes,patches,dominance=.8):
    """Require two distinct source views to support each patch's component."""
    weights=np.asarray(weights,float);classes=np.asarray(classes);patches=np.asarray(patches)
    if weights.ndim!=2 or classes.shape!=weights.shape or patches.shape!=(weights.shape[1],):raise ValueError('Mismatched component evidence.')
    if not .8<=dominance<=1:raise ValueError('Invalid component confidence limit.')
    if not np.isfinite(weights).all() or np.any(weights<0) or not np.isin(classes,[0,1,2]).all():raise ValueError('Invalid component evidence.')
    target=np.zeros(weights.shape[1],int);records=[]
    for patch in np.unique(patches):
        scope=patches==patch;scores=np.array([np.sum(weights[:,scope]*(classes[:,scope]==k)) for k in (1,2)])
        kind=int(np.argmax(scores))+1;ratio=float(scores[kind-1]/max(scores.sum(),1e-9))
        source_support=np.any((classes[:,scope]==kind)&(weights[:,scope]>.002),axis=1)
        accepted=bool(source_support.sum()>=2 and ratio>=dominance)
        if accepted:target[scope]=kind
        records.append(dict(patch=int(patch),component=kind,accepted=accepted,dominance=ratio,supporting_views=int(source_support.sum())))
    return target,records


def select_component_sources(colors,weights,source_classes,target_classes,patches,
                             eligible,protected,*,minimum_support=1,dominance=.9):
    colors=np.asarray(colors,float);weights=np.asarray(weights,float)
    source_classes=np.asarray(source_classes);target_classes=np.asarray(target_classes)
    patches=np.asarray(patches);eligible=np.asarray(eligible,bool);protected=np.asarray(protected,bool)
    if colors.ndim!=3 or colors.shape[2]!=3:raise ValueError('Expected source/view RGB samples.')
    if weights.ndim!=2:raise ValueError('Expected source/view visibility weights.')
    views,count=weights.shape
    if colors.shape!=(views,count,3) or source_classes.shape!=(views,count) or any(a.shape!=(count,) for a in (target_classes,patches,eligible,protected)):
        raise ValueError('Mismatched component observations.')
    if minimum_support not in (1,2) or not .8<=dominance<=1:raise ValueError('Invalid component confidence limits.')
    if not np.isfinite(colors).all() or not np.isfinite(weights).all() or np.any(weights<0) or np.any((colors<0)|(colors>1)):
        raise ValueError('Invalid RGB/visibility evidence.')
    if not np.isin(source_classes,[0,1,2]).all() or not np.isin(target_classes,[0,1,2]).all():raise ValueError('Unknown component classes.')
    visible=weights>.0001
    supported=visible&(source_classes==target_classes[None,:])&(target_classes[None,:]>0)
    known=visible&(source_classes>0)
    supporting_weight=np.sum(weights*supported,axis=0)
    known_weight=np.sum(weights*known,axis=0)
    agreement=supporting_weight/np.maximum(known_weight,1e-9)
    enough=supported.sum(0)>=minimum_support
    valid=enough&(agreement>=dominance)&eligible&~protected
    # Reject conflicting colors when two sources claim the same component.
    low=np.min(np.where(supported[:,:,None],colors,1),axis=0)
    high=np.max(np.where(supported[:,:,None],colors,0),axis=0)
    compatible=np.max(high-low,axis=1)<=.15
    valid&=compatible
    selected=np.full(count,-1,int);regions=[]
    for patch,kind in np.unique(np.c_[patches[valid],target_classes[valid]],axis=0):
        scope=valid&(patches==patch)&(target_classes==kind)
        scores=np.sum(weights[:,scope]*supported[:,scope],axis=1)
        if not scores.any():continue
        source=int(np.argmax(scores));use=scope&supported[source]
        selected[use]=source
        regions.append(dict(patch=int(patch),component=int(kind),source=source,samples=int(use.sum())))
    # Disjoint reasons identify the first failed gate, rather than hiding a
    # no-op behind a successful experiment-completed flag.
    pending=eligible.copy();reasons={}
    for name,failed in [('protected',protected),('unknown_component',target_classes==0),
                        ('insufficient_support',~enough),('component_disagreement',agreement<dominance),
                        ('color_disagreement',~compatible),('chosen_source_unavailable',selected<0)]:
        reasons[name]=int((pending&failed).sum());pending&=~failed
    reasons['selected']=int(pending.sum())
    return selected,dict(selected_samples=int((selected>=0).sum()),regions=regions,
        eligible_samples=int(eligible.sum()),decision_counts=reasons,
        rejected_ambiguous=int((eligible&~protected&(agreement<dominance)).sum()),minimum_support=minimum_support,
        dominance=dominance,limitation='One source per connected normal/component patch; approximate masks and volume are not semantic proof.')
