"""Separate measurable shape and paint evidence; never infer semantic certainty."""
import numpy as np
import cv2
from PIL import Image
from scipy.ndimage import distance_transform_edt
from app.region_masks import closed_eye_features


def head_image_metrics(reference,rendered,mask,nose_box=None):
    mask=np.asarray(mask)>128
    reference=reference.convert('RGB');rendered=rendered.convert('RGB')
    a=np.asarray(reference,float)/255;b=np.asarray(rendered,float)/255
    region=cv2.erode(mask.astype('uint8'),np.ones((3,3),np.uint8))>0
    if region.sum()<40:return dict(valid=False,reason='Insufficient head evidence.')
    edges=[]
    for image in (reference,rendered):edges.append((cv2.Canny(np.asarray(image),70,140)>0)&region)
    distances=[]
    for i in range(2):
        if not edges[i].any():distances.append(0. if not edges[1-i].any() else 12.)
        elif not edges[1-i].any():distances.append(12.)
        else:distances.append(float(np.minimum(distance_transform_edt(~edges[1-i])[edges[i]],12).mean()))
    expected=closed_eye_features(reference,mask.astype('uint8')*255,nose_box)
    found=closed_eye_features(rendered,mask.astype('uint8')*255,nose_box)
    return dict(valid=True,rgb_mae=float(np.abs(a[region]-b[region]).mean()),edge_chamfer_pixels=float(np.mean(distances)),
        dark_feature_count=len(found),reference_dark_feature_count=len(expected),
        features=found,reference_features=expected,
        limitation='Dark components are appearance hypotheses, not semantic eye/face detections. RGB and edges also measure shape/camera disagreement.')


def shape_mask_metrics(expected,rendered):
    a=np.asarray(expected)>128;b=np.asarray(rendered,bool)
    union=(a|b).sum()
    return dict(valid=bool(a.sum()>40 and b.sum()>40),silhouette_iou=float((a&b).sum()/max(1,union)),
        limitation='Agreement with a predicted head mask; not proof of head count, anatomy or depth fidelity.')


def head_reference_contract(images,masks,parts):
    required=('front','left','right','front_left','front_right')
    if not all(r in masks and r in images for r in required):return dict(accepted=False,reason='Five accepted head masks are required.')
    from app.parts import select_head
    head=select_head(parts['detections'].get('front',[]))
    if head is None:return dict(accepted=False,reason='No confident target head.')
    rgba=np.asarray(images['front']);yy,xx=np.nonzero(rgba[:,:,3]>128)
    object_area=max(1,np.ptp(xx)*np.ptp(yy)) if len(xx) else 1
    box=np.asarray(head['box']);relative=float(np.prod(box[2:]-box[:2])/object_area)
    if relative>.35:return dict(accepted=False,reason='Head hypothesis covers too much of the object; possible vehicle/character ambiguity.',head_object_area=relative)
    metrics={r:head_image_metrics(images[r],images[r],masks[r],parts.get('landmarks',{}).get(r,{}).get('nose_box')) for r in ('front','front_left','front_right')}
    counts={r:m.get('reference_dark_feature_count',0) for r,m in metrics.items()}
    accepted=counts==dict(front=2,front_left=1,front_right=1)
    return dict(accepted=accepted,reason='Narrow closed-eye reference contract passed.' if accepted else 'Unsupported/ambiguous facial marks: no automatic eye repair.',reference_counts=counts,head_object_area=relative,
        limitation='One prominent target head with closed-eye appearance only; vehicle faces, open eyes and beards require another evaluator.')


def choose_head_repair(baseline,candidate,geometry_unchanged=True):
    roles=('front_left','front_right')
    report=dict(accepted=False,heldout_roles=list(roles),geometry_unchanged=geometry_unchanged)
    if not geometry_unchanged:return dict(report,reason='Paint-only attempt changed geometry.')
    if any(not baseline.get(r,{}).get('valid') or not candidate.get(r,{}).get('valid') for r in roles):return dict(report,reason='Two reserved views are required.')
    before=float(np.mean([baseline[r]['rgb_mae'] for r in roles]));after=float(np.mean([candidate[r]['rgb_mae'] for r in roles]))
    edge_before=float(np.mean([baseline[r]['edge_chamfer_pixels'] for r in roles]));edge_after=float(np.mean([candidate[r]['edge_chamfer_pixels'] for r in roles]))
    def count_error(metrics,role):return abs(metrics[role]['dark_feature_count']-metrics[role]['reference_dark_feature_count'])
    checks=[r for r in ('front','left','right','front_left','front_right') if r in baseline and r in candidate]
    count_ok=all(count_error(candidate,r)<=count_error(baseline,r) for r in checks)
    # Reject improvements from erasing legitimate marks or worsening one side.
    per_view=all(candidate[r]['rgb_mae']<=baseline[r]['rgb_mae']*1.02 and candidate[r]['edge_chamfer_pixels']<=baseline[r]['edge_chamfer_pixels']*1.05 for r in checks)
    accepted=after<before*.97 and edge_after<=edge_before and count_ok and per_view
    return dict(report,accepted=bool(accepted),rgb_before=before,rgb_after=after,edge_before=edge_before,edge_after=edge_after,
        feature_counts_not_worse=count_ok,per_view_not_worse=per_view,reason='Reserved paint evidence improved.' if accepted else 'Candidate failed reserved-view paint gates; preserve control.',
        limitation='Development-view validation and appearance metrics, not a general semantic quality score.')
