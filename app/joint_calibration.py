"""Bounded joint image-plane calibration, with independent feature validation.

This cannot estimate a new camera angle or repair depth. Contour samples are
view-dependent constraints, never asserted to be homologous 3D landmarks.
"""
import cv2
import numpy as np
from scipy.ndimage import distance_transform_edt, map_coordinates
from scipy.optimize import least_squares
from app.head_projection import project_pixels
from app.surface_anchors import fit_free_feature


def nostril_features(image, head_mask, eyes, nose_box=None):
    """Compact dark marks below confirmed eyes; ambiguous counts must abstain."""
    mask=np.asarray(head_mask)>128
    if not eyes or not mask.any():return []
    yy,xx=np.nonzero(mask);height=max(1,yy.max()-yy.min())
    eye_y=float(np.mean([f['center'][1] for f in eyes]))
    rgb=np.asarray(image.convert('RGB'),float)/255
    # Keep source outlines out of the candidate set without eroding small marks.
    inner=cv2.erode(mask.astype('uint8'),np.ones((3,3),np.uint8))>0
    dark=(rgb.mean(2)<.29)&inner
    _,labels,stats,centers=cv2.connectedComponentsWithStats(dark.astype('uint8'),8)
    result=[]
    for index,(box,center) in enumerate(zip(stats[1:],centers[1:]),1):
        x,y,w,h,area=box;aspect=w/max(1,h);compactness=area/max(1,w*h)
        if not (eye_y+2<center[1]<eye_y+height*.20 and .65<=aspect<=1.8 and compactness>=.5
                and .001<=area/mask.sum()<=.012):continue
        if nose_box is not None and not np.all((center>=nose_box[:2])&(center<=nose_box[2:])):continue
        component=labels==index;ring=(cv2.dilate(component.astype('uint8'),np.ones((7,7),np.uint8))>0)&mask&~component
        contrast=float(rgb.mean(2)[ring].mean()-rgb.mean(2)[component].mean()) if ring.any() else 0
        if contrast<.08:continue
        result.append(dict(center=center.tolist(),box=[int(x),int(y),int(x+w),int(y+h)],
                           dark_pixels=int(area),compactness=float(compactness),contrast=contrast))
    return sorted(result,key=lambda f:f['center'][0])


def image_plane_matrix(matrix, correction):
    """Apply (dx, dy in 512px coordinates, log scale), without changing pose."""
    dx,dy,log_scale=np.asarray(correction,float);scale=np.exp(log_scale)
    transform=np.eye(4);transform[0,0]=transform[1,1]=scale
    transform[0,3]=2*dx/511;transform[1,3]=-2*dy/511
    return transform@np.asarray(matrix)


def contour_points(mask, count=160):
    contours,_=cv2.findContours(np.uint8(mask),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)
    if not contours:return np.empty((0,2))
    points=np.concatenate([c[:,0,:] for c in contours if len(c)>=8],axis=0) if any(len(c)>=8 for c in contours) else np.empty((0,2))
    return points[np.linspace(0,len(points)-1,min(count,len(points))).astype(int)].astype(float) if len(points) else points


def signed_distance(mask):
    # OpenCV contour vertices lie on foreground boundary pixels. Give these
    # pixels zero distance so identical silhouettes have a zero residual;
    # otherwise the optimizer invents a subpixel shrink even for a perfect fit.
    return distance_transform_edt(~mask)-distance_transform_edt(mask)+mask


def transform_pixels(pixels,correction):
    dx,dy,log_scale=correction
    return (np.asarray(pixels)-255.5)*np.exp(log_scale)+255.5+[dx,dy]


def contour_residual(source_points,target_points,source_sdf,target_sdf,correction):
    forward=transform_pixels(source_points,correction)
    dx,dy,log_scale=correction
    reverse=(target_points-255.5-[dx,dy])*np.exp(-log_scale)+255.5
    return np.r_[map_coordinates(target_sdf,[forward[:,1],forward[:,0]],order=1,mode='nearest'),
                 map_coordinates(source_sdf,[reverse[:,1],reverse[:,0]],order=1,mode='nearest')*np.exp(log_scale)]


def evaluate_tracks(views,tracks):
    """Triangulate using two observations and measure the omitted third."""
    records=[]
    for name,observations in tracks.items():
        for index,observation in enumerate(observations):
            training=[o for i,o in enumerate(observations) if i!=index]
            fit=fit_free_feature(views,training)
            row=dict(track=name,role=observation['role'],training_roles=[o['role'] for o in training],stable=fit.get('accepted',False))
            if row['stable']:
                projected=project_pixels([fit['point']],views[observation['role']]['matrix'])[0]
                error=float(np.linalg.norm(projected-observation['pixel']))
                row.update(pixels=error,normalized=error/views[observation['role']].get('scale',512))
            records.append(row)
    valid=bool(records and all(r['stable'] and 'pixels' in r for r in records))
    return dict(stable=valid,mean_pixels=float(np.mean([r['pixels'] for r in records])) if valid else None,
                max_normalized=max(r['normalized'] for r in records) if valid else None,observations=records)


def joint_image_calibration(views,masks,tracks,training_names,fixed_role='front',max_shift=12,max_scale=.03):
    """Train on selected tracks + contours; other tracks never enter the fit.

    A fold needs at least two independent training tracks and one held-out
    track. Repeated observations alone cannot substitute for feature diversity.
    """
    training={k:v for k,v in tracks.items() if k in training_names}
    validation={k:v for k,v in tracks.items() if k not in training_names}
    report=dict(accepted=False,automatic_application=False,geometry_changed=False,paint_changed=False,
                method='joint bounded image-plane bundle + symmetric silhouette distance',fixed_role=fixed_role,
                training_tracks=list(training),validation_tracks=list(validation),
                limitations=['No camera angle or depth correction','Contours are not homologous landmarks','Stylized marks and region masks are hypotheses'])
    if len(training)<2 or not validation or fixed_role not in views:
        return dict(report,reason='Insufficient independent training/validation tracks.')
    if any(len(observations)<3 or len({o['role'] for o in observations})!=len(observations)
           or any(o['role'] not in views or not np.isfinite(o['pixel']).all() or np.shape(o['pixel'])!=(2,) for o in observations)
           for observations in tracks.values()):
        return dict(report,reason='Invalid or insufficient three-view observations.')
    if any(not np.isfinite(v['matrix']).all() or not np.isfinite(v['position']).all() or v.get('scale',512)<=0 for v in views.values()):
        return dict(report,reason='Invalid camera input.')
    if max_shift<=0 or not 0<max_scale<1:return dict(report,reason='Invalid correction limits.')
    if any(r not in masks or any(np.shape(m)!=(512,512) for m in masks[r]) for r in views):
        return dict(report,reason='Expected two 512px silhouette masks per view.')
    roles=[r for r in views if r!=fixed_role];points=[];names=[]
    for name,observations in training.items():
        fit=fit_free_feature(views,observations)
        if not fit.get('accepted'):return dict(report,reason='Unstable training triangulation.')
        points.append(fit['point']);names.append(name)
    contours={}
    for role in views:
        source,target=[np.asarray(m,bool) for m in masks[role]]
        a,b=contour_points(source),contour_points(target)
        if len(a)<20 or len(b)<20:return dict(report,reason='Insufficient contour support.')
        # A separate interleaved sample is evaluated after fitting.
        contours[role]=(a,b,signed_distance(source),signed_distance(target))
    dimension=3*len(roles);initial=np.r_[np.zeros(dimension),np.asarray(points).ravel()]
    def unpack(parameters):
        corrections={fixed_role:np.zeros(3)}
        corrections.update({r:parameters[i*3:i*3+3] for i,r in enumerate(roles)})
        cameras={r:dict(v,matrix=image_plane_matrix(v['matrix'],corrections[r])) for r,v in views.items()}
        return corrections,cameras,parameters[dimension:].reshape(-1,3)
    def residual(parameters):
        corrections,cameras,points=unpack(parameters);values=[]
        for index,name in enumerate(names):
            for observation in training[name]:
                view=cameras[observation['role']]
                values.extend((project_pixels([points[index]],view['matrix'])[0]-observation['pixel'])/(.015*view.get('scale',512)))
        for role,(a,b,source_sdf,target_sdf) in contours.items():
            values.extend(contour_residual(a[::2],b[::2],source_sdf,target_sdf,corrections[role])/np.sqrt(len(a[::2])+len(b[::2])))
        # Small correction prior limits compensation for wrong geometry.
        values.extend(parameters[:dimension]/np.tile([max_shift,max_shift,np.log1p(max_scale)],len(roles)))
        return np.asarray(values)
    low=np.r_[np.tile([-max_shift,-max_shift,-np.log1p(max_scale)],len(roles)),np.full(3*len(points),-np.inf)]
    high=np.r_[np.tile([max_shift,max_shift,np.log1p(max_scale)],len(roles)),np.full(3*len(points),np.inf)]
    fit=least_squares(residual,initial,bounds=(low,high),max_nfev=100,loss='soft_l1',f_scale=1)
    corrections,cameras,_=unpack(fit.x)
    held_before=evaluate_tracks(views,validation);held_after=evaluate_tracks(cameras,validation)
    contour_report={}
    for role,(a,b,source_sdf,target_sdf) in contours.items():
        source,target=[np.asarray(m,bool) for m in masks[role]];dx,dy,log_scale=corrections[role];scale=np.exp(log_scale)
        warp=np.array([[scale,0,255.5*(1-scale)+dx],[0,scale,255.5*(1-scale)+dy]])
        warped=cv2.warpAffine(source.astype('uint8'),warp,(512,512),flags=cv2.INTER_NEAREST)>0
        def iou(m):return float((m&target).sum()/max(1,(m|target).sum()))
        before=iou(source);after=iou(warped)
        contour_report[role]=dict(before_iou=before,after_iou=after,loss=before-after,
            heldout_before_pixels=float(np.mean(np.abs(contour_residual(a[1::2],b[1::2],source_sdf,target_sdf,np.zeros(3))))),
            heldout_after_pixels=float(np.mean(np.abs(contour_residual(a[1::2],b[1::2],source_sdf,target_sdf,corrections[role])))))
    improvement=(1-held_after['mean_pixels']/max(held_before['mean_pixels'],1e-8)) if held_before['stable'] and held_after['stable'] else None
    contour_ok=all(v['loss']<=.005 for v in contour_report.values())
    bounds_saturated=bool(np.any(np.abs(fit.x[:dimension])>=high[:dimension]*.995))
    meaningful_gain=bool(held_before['stable'] and held_after['stable'] and held_before['mean_pixels']-held_after['mean_pixels']>=.5)
    accepted=bool(fit.success and not bounds_saturated and contour_ok and meaningful_gain and improvement is not None and improvement>=.05 and held_after['max_normalized']<=.05)
    report.update(accepted=accepted,reason='Independent feature and contour gates passed.' if accepted else 'Independent feature/contour gates failed; keep established projection.',
                  optimizer_success=bool(fit.success),evaluations=int(fit.nfev),corrections={r:c.tolist() for r,c in corrections.items()},
                  validation_before=held_before,validation_after=held_after,validation_improvement=improvement,
                  contours=contour_report,contour_gate=contour_ok,bounds_saturated=bounds_saturated,
                  training_before=evaluate_tracks(views,training),training_after=evaluate_tracks(cameras,training),
                  bounds=dict(shift_pixels=max_shift,scale_fraction=max_scale),
                  gates=dict(contours=contour_ok,interior_solution=not bounds_saturated,meaningful_gain=meaningful_gain,
                             independent_error=bool(held_after['stable'] and held_after['max_normalized']<=.05)))
    return report


def analyze_joint_head_calibration(views,depth,images,eyes,eye_tracks,order,original_eye_boxes,patches,parts,region_masks,references,output,mesh=None):
    """Production diagnostic adapter. Candidates never replace paint cameras."""
    import json
    from pathlib import Path
    from PIL import Image,ImageDraw
    from app.parts import select_head
    from app.head_projection import expanded_head_box
    tracks={k:t['observations'] for k,t in eye_tracks.items() if len(t.get('observations',[]))==3}
    nostrils={};transforms={};masks={};roles=tuple(views)
    for role in roles:
        if role not in region_masks:continue
        reference=Image.open(Path(references)/f'{role}.png').convert('RGBA')
        nostrils[role]=nostril_features(reference,region_masks[role],eyes.get(role,[]),parts.get('landmarks',{}).get(role,{}).get('nose_box'))
        transform=np.array([[1.,0,0],[0,1.,0]])
        if role in patches:
            original=np.array(original_eye_boxes[role][0]);prepared=np.array(patches[role][1]['eye_boxes'][0])
            scale=(prepared[2:]-prepared[:2])/(original[2:]-original[:2]);offset=prepared[:2]-original[:2]*scale
            transform=np.array([[scale[0],0,offset[0]],[0,scale[1],offset[1]]])
        transforms[role]=transform
        # The SAM mask describes the skull only; the established 3D head region
        # also contains ears/accessories/neck. Comparing these different regions
        # would wrongly shrink/translate the candidate. Match the exact source
        # patch contract instead, and document the box-limited global contour.
        target=np.asarray(images[role])[:,:,3]>128
        if role not in patches:
            box=expanded_head_box(select_head(parts['detections'][role])['box'])
            yy,xx=np.indices(target.shape)
            target=target&(xx>=box[0])&(xx<=box[2])&(yy>=box[1])&(yy<=box[3])
        masks[role]=(depth[role][:,:,3]>.5,target)
    for i,(role,side) in enumerate((('front_left','left'),('front_right','right'))):
        if any(len(nostrils.get(r,[]))!=count for r,count in (('front',2),(role,2),(side,1))):continue
        # Image ordering is a correspondence hypothesis; both cross-validation
        # folds must pass before any candidate can even be recommended.
        index=order[i]
        observations=[]
        for r,feature in [('front',nostrils['front'][index]),(role,nostrils[role][index]),(side,nostrils[side][0])]:
            pixel=transforms[r]@np.r_[feature['center'],1]
            observations.append(dict(role=r,pixel=pixel.tolist()))
        tracks['nostril_'+role]=observations
    folds={}
    if set(views).issubset(masks):
        folds['eyes_train_nostrils_validate']=joint_image_calibration(views,masks,tracks,[n for n in tracks if not n.startswith('nostril_')])
        folds['nostrils_train_eyes_validate']=joint_image_calibration(views,masks,tracks,[n for n in tracks if n.startswith('nostril_')])
    report=dict(version='joint-image-plane-v1',accepted=bool(len(folds)==2 and all(f['accepted'] for f in folds.values())),
                automatic_application=False,geometry_changed=False,paint_changed=False,nostril_features=nostrils,tracks=tracks,folds=folds,
                correspondence_hypothesis='Image horizontal order in frontal/oblique drawings; single visible side mark. Not semantic identity ground truth.',
                interpretation='Cross-validation of bounded framing correction, not camera-angle/depth recovery. Existing generation preserved.',
                contour_contract='Existing expanded head patch alpha; global alpha restricted to the same detector-box contract. Box boundaries are approximate, not exact skull segmentation.')
    if mesh is not None and set(views).issubset(masks):
        from app.angular_calibration import analyze_angular_candidates
        report['angular_calibration']=analyze_angular_candidates(mesh,views,masks,tracks,images,parts,patches,output)
    Path(output,'joint-calibration.json').write_text(json.dumps(report,indent=2,allow_nan=False),encoding='utf-8')
    selected=folds.get('eyes_train_nostrils_validate',{}).get('corrections',{})
    canvas=Image.new('RGB',(512*len(roles),570),'#151923');draw=ImageDraw.Draw(canvas)
    for i,role in enumerate(roles):
        tile=Image.new('RGB',(512,512),'#151923');tile.paste(images[role],mask=images[role].getchannel('A'));d=ImageDraw.Draw(tile)
        if role in masks:
            source,target=masks[role]
            for points,color in [(contour_points(target,220),'#baf16d'),(contour_points(source,220),'#ef788b'),
                                  (transform_pixels(contour_points(source,220),selected.get(role,[0,0,0])),'#70cfff')]:
                for x,y in points:d.ellipse((x-1,y-1,x+1,y+1),fill=color)
        for name,observations in tracks.items():
            for observation in observations:
                if observation['role']!=role:continue
                x,y=observation['pixel'];d.ellipse((x-4,y-4,x+4,y+4),outline='#ffcb69' if name.startswith('nostril_') else '#baf16d',width=2)
        if role not in patches:
            box=np.asarray(select_head(parts['detections'][role])['box']);center=(box[:2]+box[2:])/2;edge=max(box[2:]-box[:2])*1.5
            crop=np.rint(np.r_[center-edge/2,center+edge/2]).astype(int)
            tile=tile.crop(tuple(crop)).resize((512,512),Image.Resampling.LANCZOS)
        canvas.paste(tile,(512*i,30));draw.text((512*i+8,8),role+' | enquadramento candidato',fill='white')
    draw.text((8,548),'Verde: contorno observado / rosa: anterior / azul: candidato. Amarelo: narinas de verificacao. Sem aplicacao automatica.',fill='white')
    canvas.save(Path(output,'joint-calibration.png'))
    return report
