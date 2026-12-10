"""Fit observed feature points to a visible mesh surface without moving cameras.

Reprojection residuals measure agreement with the supplied drawings, not true
3D accuracy. Ambiguous/invisible correspondences must not drive geometry edits.
"""
import numpy as np
import trimesh
from scipy.ndimage import map_coordinates,shift
from scipy.optimize import minimize,least_squares
from app.head_projection import project_pixels
from app.texturing import SurfaceRenderer


def triangulate(observations):
    rows=[]
    for view in observations:
        matrix=np.asarray(view['matrix']);u,v=np.asarray(view['pixel'])/511
        rows.extend([(2*u-1)*matrix[3]-matrix[0],(1-2*v)*matrix[3]-matrix[1]])
    _,_,vectors=np.linalg.svd(rows);point=vectors[-1]
    return point[:3]/point[3] if abs(point[3])>1e-10 else None


def fit_free_feature(views,observations):
    """Weighted free triangulation plus stability checks, independent of the mesh."""
    if len({o['role'] for o in observations})<2:return dict(accepted=False,reason='Distinct views required.')
    if any(not np.isfinite(o['pixel']).all() or not np.isfinite(views[o['role']]['matrix']).all() for o in observations):
        return dict(accepted=False,reason='Non-finite image observation or camera.')
    point=triangulate([dict(o,matrix=views[o['role']]['matrix']) for o in observations])
    if point is None or not np.isfinite(point).all():return dict(accepted=False,reason='Unstable triangulation.')
    def residual(p):
        return np.concatenate([(project_pixels([p],views[o['role']]['matrix'])[0]-o['pixel'])/views[o['role']].get('scale',512) for o in observations])
    try:fit=least_squares(residual,point,max_nfev=150,ftol=1e-10,xtol=1e-10,gtol=1e-10)
    except (ValueError,np.linalg.LinAlgError):return dict(accepted=False,reason='Unstable reprojection optimization.')
    point=fit.x
    if not np.isfinite(point).all():return dict(accepted=False,reason='Non-finite triangulation.')
    errors=[];directions=[];in_front=True
    for observation in observations:
        view=views[observation['role']];pixel=project_pixels([point],view['matrix'])[0];error=float(np.linalg.norm(pixel-observation['pixel']))
        errors.append(dict(role=observation['role'],observed=observation['pixel'],projected=pixel.tolist(),pixels=error,normalized=error/view.get('scale',512)))
        in_front&=bool((np.r_[point,1]@np.asarray(view['matrix'])[3])>0)
        ray=point-np.asarray(view['position']);directions.append(ray/max(np.linalg.norm(ray),1e-12))
    angles=[float(np.degrees(np.arccos(np.clip(a@b,-1,1)))) for i,a in enumerate(directions) for b in directions[i+1:]]
    if not np.isfinite(fit.jac).all():return dict(accepted=False,reason='Unstable reprojection Jacobian.')
    singular=np.linalg.svd(fit.jac,compute_uv=False);condition=float(singular[0]/max(singular[-1],1e-12))
    stable=bool(in_front and min(angles)>=5 and condition<1e5)
    return dict(accepted=stable,point=point.tolist(),errors=errors,minimum_ray_angle_degrees=min(angles),
                condition_number=condition,max_normalized_error=max(e['normalized'] for e in errors),
                interpretation='Agreement with fitted image cameras, not independent 3D ground truth.')


def validate_feature_track(fitter,observations,max_error=.05):
    roles={o['role'] for o in observations}
    if len(roles)<3:return dict(accepted=False,classification='insufficient_observations',observations=observations)
    free=fit_free_feature(fitter.views,observations);surface=fitter.fit(observations,max_normalized_error=max_error);holdouts=[]
    for index,observation in enumerate(observations):
        trained=fit_free_feature(fitter.views,[o for i,o in enumerate(observations) if i!=index])
        record=dict(role=observation['role'],training_roles=[o['role'] for i,o in enumerate(observations) if i!=index],stable=trained.get('accepted',False))
        if 'point' in trained:
            view=fitter.views[observation['role']];pixel=project_pixels([trained['point']],view['matrix'])[0]
            error=float(np.linalg.norm(pixel-observation['pixel']));record.update(observed=observation['pixel'],predicted=pixel.tolist(),pixels=error,normalized=error/view.get('scale',512))
        constrained=fitter.fit([o for i,o in enumerate(observations) if i!=index],max_normalized_error=max_error)
        record['surface_fit_accepted']=constrained.get('accepted',False)
        if 'point' in constrained:
            view=fitter.views[observation['role']];pixel=project_pixels([constrained['point']],view['matrix'])[0]
            error=float(np.linalg.norm(pixel-observation['pixel']))
            record.update(surface_predicted=pixel.tolist(),surface_pixels=error,surface_normalized=error/view.get('scale',512))
        holdouts.append(record)
    maximum=max((h['normalized'] for h in holdouts),default=None) if all('normalized' in h for h in holdouts) else None
    stable=free.get('accepted',False) and all(h['stable'] for h in holdouts)
    if not stable:classification='unstable_cameras'
    elif free.get('max_normalized_error',1)>max_error or maximum is None or maximum>max_error:classification='view_or_feature_inconsistency'
    elif not surface['accepted']:classification='surface_disagreement'
    else:classification='consistent'
    return dict(accepted=classification=='consistent',classification=classification,observations=observations,free=free,surface=surface,
                leave_one_view_out=holdouts,max_held_out_normalized_error=maximum,
                caveat='Held-out point is not used in its two-view fit; feature extraction still uses this same drawing set.')


def image_shift_probe(predicted_mask,reference_mask,observed,predicted,max_contour_loss=.02):
    """One-point shift hypothesis; contour tradeoff prevents false approval."""
    predicted_mask=np.asarray(predicted_mask,bool);reference_mask=np.asarray(reference_mask,bool)
    def iou(mask):return float((mask&reference_mask).sum()/max(1,(mask|reference_mask).sum()))
    baseline=iou(predicted_mask);offset=np.asarray(observed)-np.asarray(predicted);rows=[]
    for fraction in (0,.25,.5,.75,1):
        mask=shift(predicted_mask.astype(float),(offset[1]*fraction,offset[0]*fraction),order=0,mode='constant',cval=0)>.5
        score=iou(mask);loss=baseline-score
        rows.append(dict(fraction=fraction,eye_residual_pixels=float(np.linalg.norm(offset)*(1-fraction)),silhouette_iou=score,
                         silhouette_loss=loss,passes_contour_gate=bool(loss<=max_contour_loss)))
    return dict(offset_pixels=offset.tolist(),baseline_silhouette_iou=baseline,sweep=rows,automatic_application=False,
                interpretation='Image-plane translation only. One fitted point cannot validate a camera correction.')


class SurfaceAnchorFitter:
    def __init__(self,mesh,views):
        self.mesh=mesh;self.views=views;self.extent=float(mesh.extents.max());self.depth={}
        renderer=SurfaceRenderer(mesh)
        try:
            for role,view in views.items():self.depth[role]=renderer.render(view['matrix'],512,positions=True)
        finally:renderer.close()

    def observed_surface_point(self,role,pixel):
        depth=self.depth[role];pixel=np.asarray(pixel)
        if not np.isfinite(pixel).all() or np.any(pixel<0) or np.any(pixel>511):return None
        coordinate=[[pixel[1]],[pixel[0]]]
        if map_coordinates(depth[:,:,3],coordinate,order=0)[0]<.5:return None
        point=np.array([map_coordinates(depth[:,:,c],coordinate,order=1)[0] for c in range(3)])
        nearest,distance,faces=trimesh.proximity.closest_point_naive(self.mesh,[point])
        return nearest[0] if distance[0]<self.extent*.02 else None

    def residuals(self,points,observations):
        points=np.atleast_2d(points);rows=[]
        for observation in observations:
            view=self.views[observation['role']]
            projected=project_pixels(points,view['matrix'])
            rows.append((projected-np.asarray(observation['pixel']))/view.get('scale',512))
        return np.stack(rows,axis=1)

    def visibility(self,points,normals,observations):
        points=np.atleast_2d(points);visible=np.ones(len(points),bool)
        for observation in observations:
            role=observation['role'];view=self.views[role];matrix=np.asarray(view['matrix'])
            pixels=project_pixels(points,matrix);coordinates=[pixels[:,1],pixels[:,0]]
            clip=np.column_stack([points,np.ones(len(points))])@matrix.T
            depth=self.depth[role]
            surface=np.column_stack([map_coordinates(depth[:,:,c],coordinates,order=0,mode='nearest') for c in range(3)])
            alpha=map_coordinates(depth[:,:,3],coordinates,order=0,mode='constant',cval=0)
            direction=np.asarray(view['position'])-points;direction/=np.maximum(np.linalg.norm(direction,axis=1,keepdims=True),1e-8)
            visible&=(clip[:,3]>0)&(alpha>.5)&(np.linalg.norm(surface-points,axis=1)<self.extent*.02)&(np.sum(normals*direction,axis=1)>.05)
        return visible

    def fit(self,observations,max_normalized_error=.05):
        if len(observations)<2:return dict(accepted=False,reason='At least two observations are required.')
        if len({o['role'] for o in observations})<2:return dict(accepted=False,reason='Distinct views are required.')
        triangles=self.mesh.triangles;normals=self.mesh.face_normals
        # Sample several positions on each triangle so a small visible feature
        # near an edge is not rejected merely because its face center is hidden.
        barycentric=np.array([[1/3]*3,[.8,.1,.1],[.1,.8,.1],[.1,.1,.8]])
        samples=np.einsum('kj,fjd->fkd',barycentric,triangles).reshape(-1,3)
        sample_normals=np.repeat(normals,4,axis=0)
        valid=self.visibility(samples,sample_normals,observations)
        cost=np.sum(self.residuals(samples,observations)**2,axis=(1,2));cost[~valid]=np.inf
        if not np.isfinite(cost).any():return dict(accepted=False,reason='No surface is jointly visible in the selected views.')
        candidates=np.argsort(cost)[:24];solutions=[]
        for sample in candidates:
            if not np.isfinite(cost[sample]):continue
            face=int(sample//4);triangle=triangles[face]
            def point(weights):return weights[0]*triangle[0]+weights[1]*triangle[1]+(1-weights.sum())*triangle[2]
            def score(weights):return float(np.sum(self.residuals(point(weights),observations)**2))
            result=minimize(score,barycentric[sample%4,:2],method='SLSQP',bounds=[(0,1),(0,1)],
                constraints=[{'type':'ineq','fun':lambda w:1-w.sum()}],options={'maxiter':60,'ftol':1e-12})
            weights=np.r_[result.x,1-result.x.sum()]
            if weights.min() < -1e-6:continue
            anchor=point(result.x)
            if self.visibility([anchor],[normals[face]],observations)[0]:solutions.append((score(result.x),face,weights,anchor))
        if not solutions:return dict(accepted=False,reason='No optimized surface anchor passed visibility gates.')
        _,face,weights,anchor=min(solutions,key=lambda s:s[0]);errors=[]
        for observation in observations:
            view=self.views[observation['role']];projected=project_pixels([anchor],view['matrix'])[0]
            error=float(np.linalg.norm(projected-observation['pixel']))
            errors.append(dict(role=observation['role'],observed=observation['pixel'],projected=projected.tolist(),pixels=error,
                               normalized=error/view.get('scale',512)))
        raw=triangulate([dict(o,matrix=self.views[o['role']]['matrix']) for o in observations])
        maximum=max(e['normalized'] for e in errors);accepted=maximum<=max_normalized_error
        report=dict(accepted=accepted,reason='Surface/reprojection gates passed.' if accepted else 'Drawings and surface do not agree within the allowed residual.',
                    point=anchor.tolist(),face=face,barycentric=weights.tolist(),errors=errors,max_normalized_error=maximum,
                    free_triangulated_point=raw.tolist() if raw is not None else None)
        if raw is not None:
            nearest,distance,_=trimesh.proximity.closest_point_naive(self.mesh,[raw])
            report.update(free_triangulation_surface_distance=float(distance[0]),free_triangulation_surface_distance_relative=float(distance[0]/self.extent))
            report['free_projection_errors']=[dict(role=o['role'],pixels=float(np.linalg.norm(project_pixels([raw],self.views[o['role']]['matrix'])[0]-o['pixel']))) for o in observations]
        return report


def localized_deformation(mesh,controls,targets,radius,max_displacement,weights=None,strength=1):
    """Smooth, bounded Gaussian displacement; preserve topology and zero weights.

    Intended for controlled experiments. Triangle checks do not establish
    absence of self-intersections or prove that a drawing implies this shape.
    """
    controls=np.asarray(controls,float);targets=np.asarray(targets,float)
    if controls.shape!=targets.shape or controls.ndim!=2 or controls.shape[1]!=3:raise ValueError('Controls and targets must be matching Nx3 arrays.')
    if radius<=0 or max_displacement<=0 or not 0<=strength<=1:raise ValueError('Invalid deformation limits.')
    if not np.isfinite(controls).all() or not np.isfinite(targets).all():raise ValueError('Non-finite control points.')
    kernel=np.exp(-np.sum((controls[:,None]-controls[None,:])**2,axis=2)/(2*radius**2))
    if np.linalg.cond(kernel)>1e8:raise ValueError('Ambiguous or coincident controls.')
    coefficients=np.linalg.solve(kernel+np.eye(len(controls))*1e-6,targets-controls)
    field=np.exp(-np.sum((mesh.vertices[:,None]-controls[None,:])**2,axis=2)/(2*radius**2))@coefficients
    field*=strength
    length=np.linalg.norm(field,axis=1);field*=np.minimum(1,max_displacement/np.maximum(length,1e-12))[:,None]
    if weights is not None:field*=np.clip(np.asarray(weights),0,1)[:,None]
    result=mesh.copy();result.vertices=np.asarray(mesh.vertices)+field
    report=deformation_quality(mesh,result)
    report.update(radius=float(radius),strength=float(strength))
    return result,report


def deformation_quality(mesh,result):
    field=np.asarray(result.vertices)-mesh.vertices
    orientation=np.sum(mesh.face_normals*result.face_normals,axis=1)
    area_ratio=result.area_faces/np.maximum(mesh.area_faces,1e-12)
    valid_faces=mesh.area_faces>max(1e-14,float(np.median(mesh.area_faces))*1e-8)
    report=dict(max_displacement=float(np.linalg.norm(field,axis=1).max()),moved_vertex_fraction=float((np.linalg.norm(field,axis=1)>1e-8).mean()),
                reversed_triangles=int(((orientation<=0)&valid_faces).sum()),collapsed_triangles=int(((area_ratio<.1)&valid_faces).sum()),
                existing_degenerate_triangles=int((~valid_faces).sum()),
                topology_preserved=bool(np.array_equal(mesh.faces,result.faces)))
    report['accepted']=report['reversed_triangles']==0 and report['collapsed_triangles']==0
    return report


def smooth_depth_warp(mesh,center,radii,z_bounds,amplitude):
    """Single smooth depth parameter; zero displacement outside a height band.

    RAW coordinates are Z-up and front/back depth is Y. Gaussian XY influence
    and a sin-squared height envelope avoid sharp mask-boundary displacement.
    """
    center=np.asarray(center,float);radii=np.asarray(radii,float)
    if np.any(radii<=0) or z_bounds[1]<=z_bounds[0]:raise ValueError('Invalid warp support.')
    vertices=np.asarray(mesh.vertices);t=np.clip((vertices[:,2]-z_bounds[0])/(z_bounds[1]-z_bounds[0]),0,1)
    envelope=np.sin(np.pi*t)**2;envelope[(vertices[:,2]<=z_bounds[0])|(vertices[:,2]>=z_bounds[1])]=0
    gaussian=np.exp(-.5*np.sum(((vertices[:,:2]-center[:2])/radii[:2])**2,axis=1))
    result=mesh.copy();edited=vertices.copy();edited[:,1]+=amplitude*gaussian*envelope;result.vertices=edited
    report=deformation_quality(mesh,result);report.update(amplitude=float(amplitude),z_bounds=list(z_bounds),center=center.tolist(),radii=radii.tolist())
    return result,report


def analyze_head_correspondences(mesh,views,region,patches,parts,head_report,output,region_masks=None,references=None):
    """Inspection-only correspondence analysis for the optional regional pipeline."""
    import itertools,json
    from pathlib import Path
    from PIL import Image,ImageDraw
    from app.parts import select_head
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    candidates_2d=head_report.get('eye_projection_guard',{}).get('candidates',{})
    if not head_report.get('eye_projection_guard',{}).get('applied'):
        return dict(accepted=False,reason='Confident eye correspondences unavailable.',geometry_changed=False)
    head=mesh.submesh([region.mask(mesh.triangles_center)],append=True);head.visual.vertex_colors=[180,130,65,255]
    fit_views={};images={}
    roles=('front','front_left','left','front_right','right') if region_masks is not None else ('front','front_left','front_right')
    for role in roles:
        image,camera,matrix=patches[role] if role in patches else views[role]
        box=image.getbbox() if role in patches else select_head(parts['detections'][role])['box']
        fit_views[role]=dict(matrix=matrix,position=camera['position'],scale=float(np.linalg.norm(np.array(box[2:])-box[:2])))
        images[role]=image
    fitter=SurfaceAnchorFitter(head,fit_views);candidates=[]
    for order in itertools.permutations(range(2)):
        anchors={}
        for i,role in enumerate(('front_left','front_right')):
            a=np.array(candidates_2d['front'][order[i]]);b=np.array(patches[role][1]['eye_boxes'][0])
            observations=[dict(role='front',pixel=((a[:2]+a[2:])/2).tolist()),dict(role=role,pixel=((b[:2]+b[2:])/2).tolist())]
            anchors[role]=fitter.fit(observations)
        cost=sum(sum(e['normalized']**2 for e in a.get('errors',[])) if 'errors' in a else 100 for a in anchors.values())
        candidates.append(dict(order=order,cost=cost,anchors=anchors))
    ranked=sorted(candidates,key=lambda c:c['cost']);chosen=ranked[0];ratio=ranked[1]['cost']/max(1e-12,chosen['cost'])
    nose=[]
    for role in ('front','front_left','front_right'):
        box=np.array(parts['landmarks']['front']['nose_box'] if role=='front' else patches[role][1]['nose_box'])
        nose.append(dict(role=role,pixel=((box[:2]+box[2:])/2).tolist()))
    nose_anchor=fitter.fit(nose)
    accepted=bool(ratio>=1.5 and all(a['accepted'] for a in chosen['anchors'].values()))
    report=dict(accepted=accepted,reason='Eye surface correspondences passed.' if accepted else 'Surface/correspondence residual too large; no automatic geometry edit.',
                method='fixed cameras + explicit feature correspondences + visible triangle-constrained fitting',
                candidates=candidates,chosen=chosen,nose=nose_anchor,correspondence_cost_ratio=ratio,geometry_changed=False,
                coordinate_system='raw Z-up; face indices refer to the analysis head submesh, not the GLB',
                limitations=['Two views per eye','Muzzle box center is view dependent and not a deformation control','Reprojection is not independent 3D accuracy'])
    if region_masks is not None and references is not None:
        from app.region_masks import closed_eye_features
        features={}
        for role in roles:
            mask=region_masks.get(role)
            if mask is None:features[role]=[];continue
            image=Image.open(Path(references)/f'{role}.png').convert('RGBA')
            items=closed_eye_features(image,mask,parts.get('landmarks',{}).get(role,{}).get('nose_box'),min_aspect=1.6)
            features[role]=[f for f in items if f['contrast']>=.08]
        tracks={}
        for i,(role,side) in enumerate((('front_left','left'),('front_right','right'))):
            if len(features.get('front',[]))!=2 or len(features.get(role,[]))!=1 or len(features.get(side,[]))!=1:
                tracks[role]=dict(accepted=False,classification='ambiguous_feature_candidates',side_role=side,
                    candidate_counts={r:len(features.get(r,[])) for r in ('front',role,side)})
                continue
            front=features['front'][chosen['order'][i]];local=features[role][0];lateral=features[side][0]
            original=np.array(candidates_2d[role][0]);prepared=np.array(patches[role][1]['eye_boxes'][0])
            scale=(prepared[2:]-prepared[:2])/(original[2:]-original[:2])
            local_pixel=(np.array(local['center'])-original[:2])*scale+prepared[:2]
            observations=[dict(role='front',pixel=front['center']),dict(role=role,pixel=local_pixel.tolist()),dict(role=side,pixel=lateral['center'])]
            tracks[role]=validate_feature_track(fitter,observations)
            tracks[role]['side_role']=side
        report.update(analysis_version='three-view-feature-tracks-v2',third_view_analysis=dict(features=features,tracks=tracks,
            selection='Independent image shape/contrast gates; ambiguous candidates abstain instead of selecting by 3D prediction.'),
            accepted=bool(ratio>=1.5 and all(t['accepted'] for t in tracks.values())),
            limitations=['Stylized closed-eye marks only','Local head and whole-object cameras were fitted separately','Leave-one-view-out residual is diagnostic, not true 3D error'])
        report['reason']='Three-view checks passed; inspection only.' if report['accepted'] else 'Three-view checks require review; no automatic geometry edit.'
        for role,track in tracks.items():
            held=next((h for h in track.get('leave_one_view_out',[]) if h['role']==role and 'predicted' in h),None)
            if held is None:continue
            mask=fitter.depth[role][:,:,3]>.5;reference=np.array(images[role])[:,:,3]>128
            track['local_camera_shift_probe']=image_shift_probe(mask,reference,held['observed'],held['predicted'])
        from app.joint_calibration import analyze_joint_head_calibration
        report['joint_calibration']=analyze_joint_head_calibration(fit_views,fitter.depth,images,features,tracks,
            chosen['order'],candidates_2d,patches,parts,region_masks,references,output,mesh=head)
    (output/'surface-anchors.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    canvas=Image.new('RGB',(512*len(fit_views),550),'#151923');draw=ImageDraw.Draw(canvas)
    for col,(role,view) in enumerate(fit_views.items()):
        tile=Image.new('RGB',(512,512),'#151923');tile.paste(images[role],mask=images[role].getchannel('A'));d=ImageDraw.Draw(tile)
        tracking=report.get('third_view_analysis',{}).get('tracks',{})
        plotted=[t['surface'] for t in tracking.values() if 'surface' in t] if tracking else list(chosen['anchors'].values())+[nose_anchor]
        for anchor in plotted:
            for error in anchor.get('errors',[]):
                if error['role']!=role:continue
                u,v=error['observed'];x,y=error['projected'];d.ellipse((u-4,v-4,u+4,v+4),outline='#baf16d',width=2)
                d.line((u,v,x,y),fill='#ef788b',width=2);d.line((x-4,y,x+4,y),fill='#ef788b',width=2);d.line((x,y-4,x,y+4),fill='#ef788b',width=2)
        for track in tracking.values():
            for error in track.get('leave_one_view_out',[]):
                if error['role']!=role or 'predicted' not in error:continue
                x,y=error['predicted'];d.rectangle((x-3,y-3,x+3,y+3),outline='#70cfff',width=2)
        if role not in patches:
            box=np.array(select_head(parts['detections'][role])['box']);center=(box[:2]+box[2:])/2;edge=max(box[2:]-box[:2])*1.35
            crop=np.rint(np.r_[center-edge/2,center+edge/2]).astype(int);tile=tile.crop(tuple(crop)).resize((512,512),Image.Resampling.LANCZOS)
        canvas.paste(tile,(col*512,32));draw.text((col*512+8,7),role+' | observado / superficie estimada',fill='white')
    canvas.save(output/'anchor-reprojection.png')
    return report
