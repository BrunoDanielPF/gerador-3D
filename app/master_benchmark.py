"""Paired dense-master benchmark helpers; no held-out fitting or topology repair."""
import numpy as np
import trimesh


def outward_copy(mesh):
    """Normalize winding only, without moving vertices or changing triangles."""
    result=mesh.copy();result.fix_normals(multibody=True)
    if not np.array_equal(result.vertices,mesh.vertices) or not np.array_equal(np.sort(result.faces,axis=1),np.sort(mesh.faces,axis=1)):
        raise ValueError('Winding normalization changed the native surface.')
    return result,dict(changed_face_winding=int(np.any(result.faces!=mesh.faces,axis=1).sum()),vertices_exact=True,triangle_surfaces_exact=True,
        interpretation='Evaluation/display orientation only; no repair, decimation, vertex displacement or component deletion.')


def frame_master(mesh,target_bounds,yaw):
    bounds=np.asarray(target_bounds,float)
    if bounds.shape!=(2,3) or not np.isfinite(bounds).all() or np.any(bounds[1]<=bounds[0]) or yaw not in (0,90,180,270):raise ValueError('Valid target bounds and a canonical yaw required.')
    rotation=trimesh.transformations.rotation_matrix(np.radians(yaw),[0,1,0]);rotated=trimesh.transform_points(mesh.vertices,rotation)
    extent=float(np.ptp(rotated,axis=0).max())
    if not np.isfinite(extent) or extent<=1e-8:raise ValueError('Finite native master required.')
    scale=float((bounds[1]-bounds[0]).max()/extent);center=(rotated.min(0)+rotated.max(0))/2
    transform=rotation.copy();transform[:3,:3]*=scale;transform[:3,3]=bounds.mean(0)-center*scale
    output=mesh.copy();output.apply_transform(transform)
    return output,transform


def placement_transform(center,parameters):
    center=np.asarray(center,float);p=np.asarray(parameters,float)
    if center.shape!=(3,) or p.shape!=(4,) or not np.isfinite(np.r_[center,p]).all() or p[3]<=0:raise ValueError('Finite bounded placement required.')
    transform=np.eye(4);transform[:3,:3]*=p[3];transform[:3,3]=center*(1-p[3])+p[:3]
    return transform


def screen_placement_transform(matrix,center,parameters):
    """Fix center depth: a frontal silhouette cannot identify depth translation."""
    matrix=np.asarray(matrix,float);center=np.asarray(center,float);p=np.asarray(parameters,float)
    if matrix.shape!=(4,4) or center.shape!=(3,) or p.shape!=(3,) or not np.isfinite(np.r_[matrix.ravel(),center,p]).all() or p[2]<=0:raise ValueError('Finite frontal placement required.')
    right=matrix[0,:3];up=matrix[1,:3]
    if min(np.linalg.norm(right),np.linalg.norm(up))<1e-8:raise ValueError('Valid projection basis required.')
    right=right/np.linalg.norm(right);up=up/np.linalg.norm(up)
    transform=np.eye(4);transform[:3,:3]*=p[2];transform[:3,3]=center*(1-p[2])+p[0]*right+p[1]*up
    return transform


def fit_front_frame(mesh,matrix,mask,center,extent):
    from scipy.optimize import minimize
    from PIL import Image
    from app.texturing import SurfaceRenderer
    proxy=mesh.simplify_quadric_decimation(face_count=8000) if len(mesh.faces)>8000 else mesh.copy();vertices=proxy.vertices.copy();normals=proxy.vertex_normals.copy()
    expected=np.asarray(Image.fromarray(np.uint8(np.asarray(mask)>128)*255).resize((128,128),Image.Resampling.NEAREST))>128;renderer=SurfaceRenderer(proxy,clay=True)
    def objective(parameters):
        moved=trimesh.transform_points(vertices,screen_placement_transform(matrix,center,parameters))
        with renderer.ctx:renderer.buffer.write(np.c_[moved,normals].astype('f4').tobytes())
        alpha=renderer.render(matrix,128)[:,:,3]>.5
        return 1-float((alpha&expected).sum()/max(1,(alpha|expected).sum()))+.0001*np.sum(np.r_[parameters[:2]/extent,parameters[2]-1]**2)
    try:
        initial=np.array([0.,0.,1.]);before=objective(initial)
        fit=minimize(objective,initial,method='Powell',bounds=[(-extent*.25,extent*.25)]*2+[(.6,1.4)],options=dict(maxfev=1000,maxiter=20,xtol=.0002,ftol=.0001))
        parameters=fit.x if fit.fun<before else initial
    finally:renderer.close()
    transform=screen_placement_transform(matrix,center,parameters);output=mesh.copy();output.apply_transform(transform)
    return output,transform,dict(parameters=parameters.tolist(),optimizer_success=bool(fit.success),evaluations=int(fit.nfev),training_roles=['front'],camera_changed=False,center_depth_fixed=True)


def metrics_summary(metrics,roles):
    valid=[r for r in roles if r in metrics and metrics[r].get('valid') and metrics[r].get('contour_pixels') is not None]
    return dict(expected_views=len(roles),valid_views=len(valid),complete=len(valid)==len(roles),
        mean_contour_pixels=float(np.mean([metrics[r]['contour_pixels'] for r in valid])) if valid else None,
        mean_iou=float(np.mean([metrics[r]['iou'] for r in valid])) if valid else None,
        limitation='Means include valid views only; incomplete coverage cannot pass the screen.')


def compare_geometry(before,after,roles):
    a=metrics_summary(before,roles);b=metrics_summary(after,roles)
    if not a['complete'] or not b['complete']:return dict(accepted=False,before=a,after=b,reason='Incomplete reserved coverage.')
    gain=a['mean_contour_pixels']-b['mean_contour_pixels'];stable=all(after[r]['iou']>=before[r]['iou']-.005 and after[r]['contour_pixels']<=before[r]['contour_pixels']*1.05 for r in roles)
    return dict(accepted=bool(gain>=max(.2,a['mean_contour_pixels']*.05) and stable),before=a,after=b,absolute_gain_pixels=gain,all_views_stable=stable,global_promotion=False)
