"""Measure projected head proportions independently of painting."""
import math
import numpy as np


def _binary(image):
    array = np.asarray(image)
    if array.ndim != 2:
        raise ValueError('Expected a two-dimensional silhouette.')
    return array if array.dtype == bool else array > 128


def head_band_error(reference_alpha, rendered_alpha, head_mask):
    a,b,mask=map(_binary,(reference_alpha,rendered_alpha,head_mask))
    if a.shape != b.shape or a.shape != mask.shape:
        raise ValueError('Silhouettes must use the same camera and resolution.')
    yy,xx=np.nonzero(mask)
    if len(xx)<40:return dict(valid=False,reason='No accepted head mask.')
    h=np.ptp(yy);w=np.ptp(xx)
    if h<8 or w<8:return dict(valid=False,reason='Head mask is too narrow to measure.')
    # Measure the middle skull band, excluding the fruit/ears above and scarf below.
    rows=np.arange(int(yy.min()+h*.35),int(yy.min()+h*.70)+1)
    x0=max(0,int(xx.min()-w*.4));x1=min(mask.shape[1],int(xx.max()+w*.4)+1)
    errors=[];ratios=[]
    for y in rows:
        left=np.flatnonzero(a[y,x0:x1]);right=np.flatnonzero(b[y,x0:x1])
        if len(left)<8 or len(right)<8:continue
        expected=np.array([left.min(),left.max()]);predicted=np.array([right.min(),right.max()])
        errors.append(float(np.abs(expected-predicted).mean()));ratios.append(float(np.ptp(predicted)/max(1,np.ptp(expected))))
    return dict(valid=len(errors)>=max(3,len(rows)//2),boundary_error_pixels=float(np.mean(errors)) if errors else None,
        projected_width_ratio=float(np.median(ratios)) if ratios else None,rows=len(errors),
        limitation='Projected skull-band widths at fixed cameras; not physical 3D dimensions or proof of the cause of elongation.')


# Screening gates for a geometry preview, not authorization to replace a painted model.
GEOMETRY_GATES = dict(min_head_improvement=.10, max_view_head_regression=.05,
                      max_view_iou_loss=.01, max_runtime_ratio=1.5, min_head_views=3)


def assess_scale_candidate(report):
    """Reject local gains that lose another view, closure or measured efficiency."""
    variants=report.get('variants',{})
    baseline,candidate=variants.get('original',{}),variants.get('shared',{})
    reasons,errors=[],[]
    if not report.get('source_assets_unchanged'):reasons.append('source_not_preserved')
    if not baseline.get('closed') or not candidate.get('closed'):reasons.append('open_geometry')
    bt,ct=baseline.get('wall_seconds',0),candidate.get('wall_seconds',0)
    if not all(isinstance(v,(int,float)) and math.isfinite(v) and v>0 for v in (bt,ct)) or ct/bt>GEOMETRY_GATES['max_runtime_ratio']:
        reasons.append('runtime_gate')
    for role in ('front','left','back','right'):
        old=baseline.get('views',{}).get(role,{})
        new=candidate.get('views',{}).get(role,{})
        a,b=old.get('silhouette_iou'),new.get('silhouette_iou')
        if not all(isinstance(v,(int,float)) and math.isfinite(v) and 0<=v<=1 for v in (a,b)):
            reasons.append(f'{role}:missing_silhouette')
        elif a-b>GEOMETRY_GATES['max_view_iou_loss']:
            reasons.append(f'{role}:silhouette_regression')
        oh,nh=old.get('head',{}),new.get('head',{})
        if oh.get('valid') and nh.get('valid'):
            a,b=oh.get('boundary_error_pixels'),nh.get('boundary_error_pixels')
            if all(isinstance(v,(int,float)) and math.isfinite(v) and v>=0 for v in (a,b)):
                errors.append((a,b))
                if b>a*(1+GEOMETRY_GATES['max_view_head_regression']):reasons.append(f'{role}:head_regression')
    improvement=None
    if len(errors)<GEOMETRY_GATES['min_head_views']:reasons.append('insufficient_head_evidence')
    elif sum(a for a,_ in errors)<=1e-6:reasons.append('no_baseline_error_to_improve')
    else:
        improvement=1-sum(b for _,b in errors)/sum(a for a,_ in errors)
        if improvement<GEOMETRY_GATES['min_head_improvement']:reasons.append('insufficient_head_improvement')
    return dict(geometry_preview_accepted=not reasons,reasons=reasons,
                head_boundary_improvement=improvement,measured_head_views=len(errors),
                gates=GEOMETRY_GATES.copy(),applied_to_final_model=False,
                limitation='Known development cases, fixed conditioning cameras; painting and unseen geometry remain unvalidated.')
