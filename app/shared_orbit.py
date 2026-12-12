"""Research calibration of one camera orbit from cardinal silhouettes."""
import numpy as np
import trimesh
from PIL import Image
from scipy.optimize import minimize
from .coherent_control import ANGLES,CARDINALS
from .sheet_geometry import transform_camera
from .texturing import SurfaceRenderer,pose_matrix


def orbit_views(mesh,family,parameters):
    p=np.asarray(parameters,float)
    if family not in ('perspective','parallel') or p.shape!=(4,) or not np.isfinite(p).all() or p[0]<=0 or not -40<=p[1]<=60:raise ValueError('Known projection family and finite bounded orbit required.')
    extent=float(mesh.extents.max());center=mesh.bounds.mean(0);views={};shift=np.eye(3);shift[:2,2]=p[2:]
    if not np.isfinite(extent) or extent<=1e-8:raise ValueError('Finite nondegenerate geometry required.')
    for role,angle in ANGLES.items():
        az=np.radians(angle);el=np.radians(p[1]);radial=np.array([np.sin(az)*np.cos(el),np.sin(el),np.cos(az)*np.cos(el)]);distance=extent*(p[0] if family=='perspective' else 3.);eye=center+radial*distance
        if family=='perspective':matrix=pose_matrix(eye,center,(0,1,0),40)
        else:
            forward=-radial;right=np.cross(forward,[0,1,0]);right/=np.linalg.norm(right);up=np.cross(right,forward)
            view=np.eye(4);view[:3,:3]=np.array([right,up,-forward]);view[:3,3]=-view[:3,:3]@eye
            projection=np.diag([1/(extent*p[0]),1/(extent*p[0]),-2/(20-.01),1.]);projection[2,3]=-(20+.01)/(20-.01);matrix=projection@view
        views[role]=dict(matrix=transform_camera(matrix,shift),camera=dict(projection=family,position=eye.tolist(),target=center.tolist(),fov=40 if family=='perspective' else None,pixel_principal_offset=p[2:].tolist(),elevation_degrees=float(p[1]),size_relative=float(p[0]),projection_enabled=True))
    return views


def fit_shared_orbit(mesh,images,family,max_evaluations=900):
    # Reject missing cardinals; deliberately do not inspect held-out values.
    if not set(CARDINALS)<=set(images):raise ValueError('Four cardinal references required.')
    masks={};centers=[]
    for role in CARDINALS:
        image=images[role].convert('RGBA')
        if image.size!=(512,512):raise ValueError('Calibrated 512px canvas required.')
        box=image.getchannel('A').getbbox()
        if box is None:raise ValueError('Nonempty cardinal reference required.')
        centers.append((np.array(box[:2])+box[2:]-1)/2);masks[role]=np.asarray(image.getchannel('A').resize((128,128),Image.Resampling.NEAREST))>128
    proxy=mesh.simplify_quadric_decimation(face_count=8000) if len(mesh.faces)>8000 else mesh.copy();renderer=SurfaceRenderer(proxy,clay=True)
    offset=np.clip(np.mean(centers,axis=0)-255.5,-150,150);scales=(1.3,2.1,3.) if family=='perspective' else (.5,.7,.9);bounds=[(1.1,5.) if family=='perspective' else (.3,1.6),(-10,30),(-150,150),(-150,150)]
    def objective(parameters):
        views=orbit_views(mesh,family,parameters);loss=[]
        for role in CARDINALS:
            prediction=renderer.render(views[role]['matrix'],128)[:,:,3]>.5;target=masks[role];loss.append(1-float((target&prediction).sum()/max(1,(target|prediction).sum())))
        return float(np.mean(loss))
    fits=[]
    try:
        grid=sorted(((objective(p:=np.array([s,e,*offset])),p) for s in scales for e in (0.,8.,16.)),key=lambda row:row[0])
        for _,start in grid[:2]:
            fitted=minimize(objective,start,method='Powell',bounds=bounds,options=dict(maxfev=max_evaluations,maxiter=20,xtol=.0001,ftol=.00003));fits.append(dict(parameters=fitted.x.tolist(),loss=float(fitted.fun),success=bool(fitted.success),evaluations=int(fitted.nfev)))
        initial_loss,initial=grid[0];choices=[dict(parameters=initial.tolist(),loss=float(initial_loss),success=True,evaluations=0),*fits];best=min(choices,key=lambda x:x['loss'])
    finally:renderer.close()
    views=orbit_views(mesh,family,best['parameters'])
    return views,dict(family=family,parameters=best['parameters'],training_loss=best['loss'],grid_loss=float(initial_loss),optimizer_runs=fits,training_roles=list(CARDINALS),heldout_used=False,fixed_yaw=True,fixed_center=mesh.bounds.mean(0).tolist(),fixed_perspective_fov=40,proxy_triangles=len(proxy.faces),
        limitation='Known geometry and fixed object axes/center are supplied. One elevation, scale/distance and principal point for all views; not arbitrary pose recovery. Original drawings have no verified camera ground truth.')
