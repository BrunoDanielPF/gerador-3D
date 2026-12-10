"""Validate two component centers using a third view excluded from fitting."""
import itertools
import numpy as np
from app.surface_anchors import fit_free_feature
from app.head_projection import project_pixels


def pair_component_tracks(views,boxes,training_roles,validation_role,bounds):
    report=dict(accepted=False,training_roles=list(training_roles),validation_role=validation_role,cameras_changed=False,
                limitation='Box centers are view-dependent component hypotheses, not exact anatomical landmarks. Validation boxes are associated after fitting, not used to fit 3D points.')
    roles=[*training_roles,validation_role]
    if len(set(roles))!=3 or any(r not in views or len(boxes.get(r,[]))!=2 for r in roles):return dict(report,reason='Two distinct component observations in three views required.')
    centers={r:np.array([(np.asarray(b)[:2]+np.asarray(b)[2:])/2 for b in boxes[r]]) for r in roles}
    first,second=training_roles;solutions=[];bounds=np.asarray(bounds,float);margin=(bounds[1]-bounds[0])*.1
    for permutation in itertools.permutations(range(2)):
        fitted=[]
        for i,j in enumerate(permutation):
            observations=[dict(role=first,pixel=centers[first][i].tolist()),dict(role=second,pixel=centers[second][j].tolist())]
            fit=fit_free_feature(views,observations)
            if not fit.get('accepted') or np.any(np.asarray(fit['point'])<bounds[0]-margin) or np.any(np.asarray(fit['point'])>bounds[1]+margin):break
            fitted.append((observations,fit))
        if len(fitted)!=2:continue
        cost=sum(sum(e['pixels'] for e in fit['errors']) for _,fit in fitted);solutions.append((cost,permutation,fitted))
    if not solutions:return dict(report,reason='No stable bounded two-view association.')
    solutions.sort(key=lambda s:s[0]);cost,permutation,fitted=solutions[0]
    if len(solutions)>1 and solutions[1][0]-cost<1:return dict(report,reason='Ambiguous two-view component association.')
    predicted=np.array([project_pixels([fit['point']],views[validation_role]['matrix'])[0] for _,fit in fitted])
    validation_permutation=min(itertools.permutations(range(2)),key=lambda ids:np.linalg.norm(predicted-centers[validation_role][list(ids)],axis=1).sum())
    errors=np.linalg.norm(predicted-centers[validation_role][list(validation_permutation)],axis=1)
    tracks=[]
    for i,(observations,fit) in enumerate(fitted):
        tracks.append(dict(training=observations,point=fit['point'],training_error_pixels=sum(e['pixels'] for e in fit['errors'])/2,
            heldout_observed=centers[validation_role][validation_permutation[i]].tolist(),heldout_predicted=predicted[i].tolist(),heldout_error_pixels=float(errors[i])))
    accepted=bool(np.max(errors)<=512*.025 and max(t['training_error_pixels'] for t in tracks)<=4)
    return dict(report,accepted=accepted,reason='Reserved component-center errors passed.' if accepted else 'Reserved component-center errors too large.',tracks=tracks,mean_heldout_pixels=float(errors.mean()),max_heldout_pixels=float(errors.max()))
