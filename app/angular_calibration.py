"""Bounded camera-orbit bundle; validate with newly rendered silhouettes.

Optimization uses visible 3D contour samples from the original render. Those
samples are only a local approximation as occlusions change. Final contour
gates always use a fresh rasterization, not the optimization proxy.
"""
import numpy as np
from scipy.ndimage import map_coordinates
from scipy.optimize import least_squares
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation
from app.head_projection import project_pixels
from app.joint_calibration import contour_points,signed_distance,image_plane_matrix,evaluate_tracks
from app.surface_anchors import fit_free_feature
from app.texturing import SurfaceRenderer


def orbit_view(view,center,correction):
    """yaw/pitch degrees, dx/dy pixels, log scale; rotate the full camera frame."""
    yaw,pitch,dx,dy,log_scale=np.asarray(correction,float);center=np.asarray(center,float)
    radial=np.asarray(view['position'])-center
    right=np.cross(-radial,[0,0,1.]);length=np.linalg.norm(right)
    if length<1e-8:raise ValueError('Camera orbit has no stable horizontal axis.')
    yaw_rotation=Rotation.from_rotvec(np.array([0.,0.,np.radians(yaw)])).as_matrix()
    right=yaw_rotation@(right/length)
    rotation=Rotation.from_rotvec(right*np.radians(pitch)).as_matrix()@yaw_rotation
    world=np.eye(4);world[:3,:3]=rotation;world[:3,3]=center-rotation@center
    matrix=image_plane_matrix(np.asarray(view['matrix'])@np.linalg.inv(world),[dx,dy,log_scale])
    return dict(view,matrix=matrix,position=(rotation@radial+center).tolist())


def rendered_contour_metrics(source,target):
    source,target=np.asarray(source,bool),np.asarray(target,bool)
    a,b=contour_points(source,300),contour_points(target,300)
    iou=float((source&target).sum()/max(1,(source|target).sum()))
    if not len(a) or not len(b):return dict(iou=iou,symmetric_pixels=None)
    error=np.r_[cKDTree(a).query(b)[0],cKDTree(b).query(a)[0]]
    return dict(iou=iou,symmetric_pixels=float(error.mean()))


def angular_calibration(mesh,views,masks,tracks,training_names,fixed_role='front',max_angle=6,max_shift=12,max_scale=.03,max_nfev=100):
    training={k:v for k,v in tracks.items() if k in training_names};validation={k:v for k,v in tracks.items() if k not in training_names}
    report=dict(version='angular-bundle-v1',accepted=False,automatic_application=False,geometry_changed=False,paint_changed=False,
        training_tracks=list(training),validation_tracks=list(validation),fixed_role=fixed_role,
        method='bounded yaw/pitch orbit + framing + free feature points; fresh silhouette rasterization for validation',
        limitations=['Sparse stylized feature hypotheses','Original 3D contours are an optimization approximation','Reprojection is not physical depth ground truth'])
    if len(training)<2 or not validation or fixed_role not in views:return dict(report,reason='Insufficient independent tracks.')
    if not 0<max_angle<=15 or max_shift<=0 or not 0<max_scale<.2:return dict(report,reason='Invalid correction limits.')
    if any(len(obs)<3 or len({o['role'] for o in obs})!=len(obs) or any(o['role'] not in views or np.shape(o['pixel'])!=(2,) or not np.isfinite(o['pixel']).all() for o in obs) for obs in tracks.values()):
        return dict(report,reason='Invalid three-view observations.')
    if any(not np.isfinite(v['matrix']).all() or not np.isfinite(v['position']).all() or v.get('scale',512)<=0 for v in views.values()):return dict(report,reason='Invalid cameras.')
    if any(r not in masks or any(np.shape(m)!=(512,512) for m in masks[r]) for r in views):return dict(report,reason='Expected 512px silhouettes.')
    center=mesh.bounds.mean(axis=0);roles=[r for r in views if r!=fixed_role];names=list(training);points=[]
    for name in names:
        fit=fit_free_feature(views,training[name])
        if not fit.get('accepted'):return dict(report,reason='Unstable training triangulation.')
        points.append(fit['point'])
    renderer=SurfaceRenderer(mesh)
    try:
        contour_data={}
        for role,view in views.items():
            depth=renderer.render(view['matrix'],512,positions=True);source=depth[:,:,3]>.5;target=np.asarray(masks[role][1],bool)
            pixels=contour_points(source,180).astype(int);observed=contour_points(target,180)
            if len(pixels)<20 or len(observed)<20:return dict(report,reason='Insufficient rendered contour support.')
            surface=depth[pixels[:,1],pixels[:,0],:3]
            contour_data[role]=dict(points=surface,target=target,observed=observed,sdf=signed_distance(target),source=source)
        dimension=5*len(roles);limits=np.tile([max_angle,max_angle,max_shift,max_shift,np.log1p(max_scale)],len(roles))
        initial=np.r_[np.zeros(dimension),np.asarray(points).ravel()]
        def unpack(parameters):
            corrections={fixed_role:np.zeros(5)};corrections.update({r:parameters[i*5:i*5+5] for i,r in enumerate(roles)})
            cameras={r:orbit_view(v,center,corrections[r]) for r,v in views.items()}
            return corrections,cameras,parameters[dimension:].reshape(-1,3)
        def residual(parameters):
            corrections,cameras,points=unpack(parameters);values=[]
            for index,name in enumerate(names):
                for observation in training[name]:
                    view=cameras[observation['role']]
                    values.extend((project_pixels([points[index]],view['matrix'])[0]-observation['pixel'])/(.015*view.get('scale',512)))
            for role,data in contour_data.items():
                projected=project_pixels(data['points'],cameras[role]['matrix'])
                # Symmetric support: do not improve one edge by discarding the other.
                forward=map_coordinates(data['sdf'],[projected[:,1],projected[:,0]],order=1,mode='nearest')
                distance=cKDTree(projected).query(data['observed'])[0]
                values.extend(np.r_[forward,distance]/np.sqrt(len(forward)+len(distance)))
            values.extend(parameters[:dimension]/limits)
            return np.asarray(values)
        low=np.r_[-limits,np.full(3*len(points),-np.inf)];high=np.r_[limits,np.full(3*len(points),np.inf)]
        fit=least_squares(residual,initial,bounds=(low,high),max_nfev=max_nfev,loss='soft_l1',f_scale=1)
        corrections,cameras,_=unpack(fit.x);contours={}
        for role,data in contour_data.items():
            after=renderer.render(cameras[role]['matrix'],512,positions=True)[:,:,3]>.5
            before_metrics=rendered_contour_metrics(data['source'],data['target']);after_metrics=rendered_contour_metrics(after,data['target'])
            contours[role]=dict(before=before_metrics,after=after_metrics,loss=before_metrics['iou']-after_metrics['iou'])
        before=evaluate_tracks(views,validation);after=evaluate_tracks(cameras,validation)
        improvement=1-after['mean_pixels']/max(before['mean_pixels'],1e-8) if before['stable'] and after['stable'] else None
        contour_ok=all(c['loss']<=.005 and c['after']['iou']>=.65 for c in contours.values())
        saturated=bool(np.any(np.abs(fit.x[:dimension])>=limits*.995))
        meaningful=bool(before['stable'] and after['stable'] and before['mean_pixels']-after['mean_pixels']>=.5 and improvement>=.05)
        error_ok=bool(after['stable'] and after['max_normalized']<=.05)
        accepted=bool(fit.success and contour_ok and not saturated and meaningful and error_ok)
        report.update(accepted=accepted,reason='Independent angular/contour gates passed.' if accepted else 'Angular candidate failed validation; established projection retained.',
            optimizer_success=bool(fit.success),evaluations=int(fit.nfev),center=center.tolist(),
            corrections={r:c.tolist() for r,c in corrections.items()},bounds=dict(angle_degrees=max_angle,shift_pixels=max_shift,scale_fraction=max_scale),
            validation_before=before,validation_after=after,validation_improvement=improvement,contours=contours,
            training_before=evaluate_tracks(views,training),training_after=evaluate_tracks(cameras,training),
            gates=dict(contours=contour_ok,interior_solution=not saturated,meaningful_gain=meaningful,independent_error=error_ok))
        return report
    finally:renderer.close()


def analyze_angular_candidates(mesh,views,masks,tracks,images,parts,patches,output):
    import json
    from pathlib import Path
    from PIL import Image,ImageDraw
    from app.parts import select_head
    folds={}
    for label,training in [('eyes_train_nostrils_validate',[n for n in tracks if not n.startswith('nostril_')]),
                           ('nostrils_train_eyes_validate',[n for n in tracks if n.startswith('nostril_')])]:
        folds[label]=angular_calibration(mesh,views,masks,tracks,training)
    report=dict(version='angular-cross-validation-v1',accepted=all(f['accepted'] for f in folds.values()),automatic_application=False,
                geometry_changed=False,paint_changed=False,folds=folds,interpretation='Camera orbit candidates only. Both independent folds must pass; no automatic texture replacement.')
    Path(output,'angular-calibration.json').write_text(json.dumps(report,indent=2,allow_nan=False),encoding='utf-8')
    selected=folds['eyes_train_nostrils_validate'];canvas=Image.new('RGB',(512*len(views),570),'#151923');draw=ImageDraw.Draw(canvas)
    renderer=SurfaceRenderer(mesh)
    try:
        for i,(role,view) in enumerate(views.items()):
            tile=Image.new('RGB',(512,512),'#151923');tile.paste(images[role],mask=images[role].getchannel('A'));d=ImageDraw.Draw(tile)
            candidate=orbit_view(view,selected['center'],selected['corrections'][role]) if 'corrections' in selected else view
            before=renderer.render(view['matrix'],512,positions=True)[:,:,3]>.5
            after=renderer.render(candidate['matrix'],512,positions=True)[:,:,3]>.5
            for mask,color in [(masks[role][1],'#baf16d'),(before,'#ef788b'),(after,'#70cfff')]:
                for x,y in contour_points(mask,260):d.ellipse((x-1,y-1,x+1,y+1),fill=color)
            if role not in patches:
                box=np.asarray(select_head(parts['detections'][role])['box']);center=(box[:2]+box[2:])/2;edge=max(box[2:]-box[:2])*1.5
                crop=np.rint(np.r_[center-edge/2,center+edge/2]).astype(int);tile=tile.crop(tuple(crop)).resize((512,512),Image.Resampling.LANCZOS)
            canvas.paste(tile,(512*i,30));draw.text((512*i+8,8),role+' | angulos candidatos',fill='white')
        draw.text((8,548),'Contornos renderizados novamente: verde observado / rosa anterior / azul candidato angular. Modelo preservado.',fill='white')
        canvas.save(Path(output,'angular-calibration.png'))
    finally:renderer.close()
    return report
