"""Associate image marks on a visible surface without fitting held-out marks."""
import itertools
import numpy as np
from app.head_projection import project_pixels
from app.surface_anchors import fit_free_feature


def associate_feature(fitter,candidates,training_roles,validation_role,*,max_training_pixels=4,max_validation_pixels=6,ambiguity_margin=2):
    training_roles=tuple(training_roles)
    report=dict(accepted=False,training_roles=list(training_roles),validation_role=validation_role,
        limitation='Dark-mark identity hypotheses, not a semantic eye detector. Held-out marks never choose the training association.')
    if len(training_roles)!=2 or len(set(training_roles))!=2 or validation_role in training_roles:raise ValueError('Two distinct training roles and an independent validation role required.')
    if any(not 1<=len(candidates.get(r,[]))<=4 for r in (*training_roles,validation_role)):
        return dict(report,reason='Missing or excessive feature candidates.')
    if any(np.asarray(c['center']).shape!=(2,) or not np.isfinite(c['center']).all() for r in (*training_roles,validation_role) for c in candidates[r]):
        return dict(report,reason='Invalid feature coordinates.')
    solutions=[];attempts=[]
    for indices in itertools.product(*(range(len(candidates[r])) for r in training_roles)):
        observations=[dict(role=r,pixel=candidates[r][i]['center']) for r,i in zip(training_roles,indices)]
        fit=fitter.fit(observations,max_normalized_error=max_training_pixels/512)
        # Explain camera/drawing mismatch separately from constrained-surface
        # mismatch, even when no correction can be authorized.
        free=fit_free_feature(fitter.views,observations) if all(r in fitter.views for r in training_roles) else {}
        attempts.append(dict(training_indices=list(indices),surface=fit,free=free))
        if not fit.get('accepted') or not fit.get('errors'):continue
        score=float(np.mean([e['pixels'] for e in fit['errors']]))
        if max(e['pixels'] for e in fit['errors'])<=max_training_pixels:solutions.append((score,indices,fit,observations))
    report['training_attempts']=attempts
    if not solutions:return dict(report,reason='No jointly visible surface association within training tolerance.')
    solutions.sort(key=lambda x:x[0]);score,indices,fit,observations=solutions[0]
    if len(solutions)>1 and solutions[1][0]-score<ambiguity_margin:
        return dict(report,reason='Ambiguous training association.',training_costs=[s[0] for s in solutions])
    predicted=project_pixels([fit['point']],fitter.views[validation_role]['matrix'])[0]
    distances=np.array([np.linalg.norm(predicted-c['center']) for c in candidates[validation_role]])
    order=np.argsort(distances);match=int(order[0]);error=float(distances[match])
    ambiguous=len(order)>1 and distances[order[1]]-error<ambiguity_margin
    observation=dict(role=validation_role,pixel=candidates[validation_role][match]['center'])
    # Validate visibility on the existing surface, without moving the anchor.
    face=fit['face'];visible=bool(fitter.visibility([fit['point']],[fitter.mesh.face_normals[face]],[observation])[0])
    accepted=bool(error<=max_validation_pixels and not ambiguous and visible)
    return dict(report,accepted=accepted,reason='Reserved position and surface visibility passed.' if accepted else 'Reserved position, uniqueness or visibility failed.',
        point=fit['point'],face=face,training_indices=list(indices),training_observations=observations,training_error_pixels=score,
        validation=dict(predicted=predicted.tolist(),observed=observation['pixel'],candidate_index=match,error_pixels=error,ambiguous=bool(ambiguous),visible=visible))


def observed_feature_cleanup(colors,source_colors,source_weights,source_feature,source_muzzle,rendered_feature,eligible,*,minimum_views=2):
    """Replace a suspected duplicate only with concordant observed skin colors.

    Any visible expected feature or muzzle vetoes removal. No neighboring fur
    estimation, neural synthesis or component-count-only deletion.
    """
    colors=np.asarray(colors,float);samples=np.asarray(source_colors,float);weights=np.asarray(source_weights,float)
    feature=np.asarray(source_feature,bool);muzzle=np.asarray(source_muzzle,bool);rendered=np.asarray(rendered_feature,bool);eligible=np.asarray(eligible,bool)
    if colors.ndim!=2 or colors.shape[1]!=3 or samples.ndim!=3 or samples.shape[1:]!=colors.shape or weights.shape!=samples.shape[:2] or any(a.shape!=weights.shape for a in (feature,muzzle,rendered)) or eligible.shape!=(len(colors),):raise ValueError('Mismatched facial evidence.')
    if minimum_views<2 or not np.isfinite(samples).all() or not np.isfinite(colors).all() or not np.isfinite(weights).all() or np.any(weights<0) or np.any((samples<0)|(samples>1)) or np.any((colors<0)|(colors>1)):raise ValueError('Invalid facial evidence.')
    visible=weights>.002;protected=np.any(visible&(feature|muzzle),axis=0)
    suspect=(colors.mean(1)<.32)&np.any(visible&rendered,axis=0)&eligible&~protected
    light=(samples.mean(2)>.4)&(samples.min(2)>.15)&visible&~feature&~muzzle
    low=np.min(np.where(light[:,:,None],samples,1),axis=0);high=np.max(np.where(light[:,:,None],samples,0),axis=0)
    selected=suspect&(light.sum(0)>=minimum_views)&~np.any(visible&~light,axis=0)&(np.max(high-low,axis=1)<=.10)
    # One actual source per texel; do not average a partial dark mark into skin.
    source=np.argmax(np.where(light,weights,0),axis=0);output=colors.copy();ids=np.flatnonzero(selected);output[ids]=samples[source[ids],ids]
    pending=suspect.copy();reasons={}
    for name,failed in [('insufficient_light_views',light.sum(0)<minimum_views),('contradicting_observation',np.any(visible&~light,axis=0)),('color_disagreement',np.max(high-low,axis=1)>.10)]:
        reasons[name]=int((pending&failed).sum());pending&=~failed
    reasons['selected']=int(pending.sum())
    return output,selected,dict(eligible_samples=int(eligible.sum()),suspected_samples=int(suspect.sum()),decision_counts=reasons,protected_by_feature_or_muzzle=int((eligible&protected).sum()),replaced_samples=int(selected.sum()),estimated_colors=False,geometry_changed=False,
        limitation='Only observed agreeing light colors; expected features and muzzle veto removal. Other anatomy and unknown marks remain outside this narrow experiment.')
