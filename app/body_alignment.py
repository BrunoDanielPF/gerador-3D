"""Rear-body landmark hypotheses and shared oblique registration with a held-out view."""
import numpy as np
from scipy.optimize import least_squares
from app.head_projection import project_pixels


def rear_landmarks(image, detections):
    """Identify visible glass samples and red lamp centers; abstain on missing parts."""
    rgba=np.asarray(image.convert('RGBA'));rgb=rgba[:,:,:3]/255
    blue=(rgb[:,:,2]-rgb[:,:,0]>.035)&(rgb[:,:,2]-rgb[:,:,1]>.015)&(rgba[:,:,3]>230)
    red=(rgb[:,:,0]-rgb[:,:,1]>.30)&(rgb[:,:,0]-rgb[:,:,2]>.30)&(rgba[:,:,3]>230)
    windows=[d for d in detections if 'window' in d['label'] and d['score']>=.28]
    lamps=[d for d in detections if 'tail light' in d['label'] and d['score']>=.28]
    if not windows:return None,'No confident rear window.'
    def pixels(mask,box):
        x0,y0,x1,y1=np.clip(np.rint(box).astype(int),0,511)
        yy,xx=np.nonzero(mask[y0:y1+1,x0:x1+1]);return np.c_[xx+x0,yy+y0]
    lamp_points=[]
    for d in lamps:
        points=pixels(red,d['box'])
        if len(points)<25:continue
        point=np.median(points,axis=0)
        if any(np.linalg.norm(point-p)<12 for p in lamp_points):continue
        lamp_points.append(point)
    if len(lamp_points)!=2:return None,'Two distinct visible rear lamps required.'
    lamp_points.sort(key=lambda p:p[0]);lamp_mid=np.mean(lamp_points,axis=0)
    window=min(windows,key=lambda d:abs((d['box'][0]+d['box'][2])/2-lamp_mid[0]))
    glass=pixels(blue,window['box'])
    if len(glass)<50:return None,'Insufficient visible glass pixels.'
    box=np.asarray(window['box']);size=box[2:]-box[:2];normalized=(glass-box[:2])/size
    anchors=dict(window_left=glass[np.argmin(normalized.sum(axis=1))].astype(float),window_right=glass[np.argmin(1-normalized[:,0]+normalized[:,1])].astype(float))
    anchors.update(lamp_left=lamp_points[0],lamp_right=lamp_points[1])
    return anchors,'Glass samples and two lamp centers found; not exact authored keypoints.'


def image_registration(parameters,mirror=False):
    if len(parameters)==3:
        sx,dx,dy=parameters;sy=sx
    else:sx,sy,dx,dy=parameters
    dx=-dx if mirror else dx
    matrix=np.eye(4);matrix[0,0]=sx;matrix[1,1]=sy
    matrix[0,3]=2*dx/511;matrix[1,3]=-2*dy/511
    return matrix


def fit_shared_body_registration(points, matrices, observations, training='back_left', validation='back_right', *, anisotropic=False):
    """Fit one 2D similarity on one view, mirror its hypothesis into a reserved view."""
    names=sorted(points);report=dict(accepted=False,training_role=training,validation_role=validation,geometry_changed=False,cameras_changed=False,
        limitation='Shared scale/vertical shift and mirrored horizontal shift are a symmetry hypothesis for body-only sampling. Reserved view is never used to fit parameters. Glass samples and lamp centers are approximate correspondences.')
    if len(names)<4 or any(set(observations.get(role,{}))!=set(names) for role in (training,validation)):
        return None,dict(report,reason='Four corresponding body landmarks in both oblique views required.')
    p=np.array([points[n] for n in names]);observed={r:np.array([observations[r][n] for n in names]) for r in (training,validation)}
    def predicted(parameters,role):
        mirror=role!=training
        return project_pixels(p,image_registration(parameters,mirror)@matrices[role])
    initial=[1,1,0,0] if anisotropic else [1,0,0]
    bounds=([.9,.9,-12,-12],[1.1,1.1,12,12]) if anisotropic else ([.9,-12,-12],[1.1,12,12])
    fit=least_squares(lambda v:(predicted(v,training)-observed[training]).ravel(),initial,bounds=bounds,loss='soft_l1',f_scale=2)
    baseline={r:np.linalg.norm(predicted(initial,r)-observed[r],axis=1) for r in observed}
    candidate={r:np.linalg.norm(predicted(fit.x,r)-observed[r],axis=1) for r in observed}
    accepted=bool(candidate[validation].max()<=8 and candidate[validation].mean()<baseline[validation].mean()*.85 and candidate[training].mean()<baseline[training].mean()*.85)
    report.update(accepted=accepted,anisotropic=anisotropic,parameters=fit.x.tolist(),reason='Reserved body landmarks improved.' if accepted else 'Reserved body landmarks did not improve enough.',
        landmarks=names,baseline_errors={r:v.tolist() for r,v in baseline.items()},candidate_errors={r:v.tolist() for r,v in candidate.items()},
        predicted={r:predicted(fit.x,r).tolist() for r in observed},baseline_predicted={r:predicted(initial,r).tolist() for r in observed})
    return (fit.x if accepted else None),report
