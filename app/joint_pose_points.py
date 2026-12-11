"""Bounded pose/point study with a fixed frontal gauge and training-only input.

Sparse annotated drawings can be underdetermined. Priors are explicit and the
data Jacobian is reported separately from the regularized optimization.
"""
import numpy as np
from scipy.optimize import least_squares
from scipy.ndimage import map_coordinates
from app.texturing import pose_matrix
from app.head_projection import project_pixels
from app.surface_anchors import fit_free_feature


def orbit_camera(camera, yaw, pitch, center=None):
    eye=np.asarray(camera['position'],float);target=np.asarray(camera['target'],float)
    radial=eye-target;distance=np.linalg.norm(radial)
    fov=camera.get('fov',40)
    if not np.isfinite(np.r_[eye,target,yaw,pitch,fov]).all() or distance<=1e-8 or not 0<fov<170:
        raise ValueError('Finite camera and nonzero orbit radius required.')
    if center is not None:
        from scipy.spatial.transform import Rotation
        center=np.asarray(center,float)
        if center.shape!=(3,) or not np.isfinite(center).all():raise ValueError('Finite shared orbit center required.')
        radial=eye-center;azimuth=np.arctan2(radial[0],radial[2])+np.radians(yaw)
        right=np.array([np.cos(azimuth),0.,-np.sin(azimuth)])
        rotation=Rotation.from_rotvec(-right*np.radians(pitch)).as_matrix()@Rotation.from_rotvec([0,np.radians(yaw),0]).as_matrix()
        eye=center+rotation@(eye-center);target=center+rotation@(target-center)
        return dict(position=eye.tolist(),target=target.tolist(),fov=camera.get('fov',40)),pose_matrix(eye,target,(0,1,0),camera.get('fov',40))
    azimuth=np.arctan2(radial[0],radial[2])+np.radians(yaw)
    elevation=np.arcsin(np.clip(radial[1]/distance,-1,1))+np.radians(pitch)
    if abs(elevation)>=np.radians(85):raise ValueError('Camera too near orbit pole.')
    eye=target+distance*np.array([np.cos(elevation)*np.sin(azimuth),np.sin(elevation),np.cos(elevation)*np.cos(azimuth)])
    return dict(position=eye.tolist(),target=target.tolist(),fov=camera.get('fov',40)),pose_matrix(eye,target,(0,1,0),camera.get('fov',40))


def propagated_views(cameras, parameters, center=None):
    parameters=np.asarray(parameters,float)
    if parameters.shape!=(4,) or not np.isfinite(parameters).all() or np.any(np.abs(parameters)>1.000001):
        raise ValueError('Four normalized bounded lateral pose parameters required.')
    output={}
    for role,camera in cameras.items():
        side=0 if role in ('left','front_left','back_left') else 1 if role in ('right','front_right','back_right') else None
        factor=1 if role in ('left','right') else .5
        yaw=pitch=0.
        if side is not None:yaw,pitch=parameters[side*2:side*2+2]*[8*factor,6*factor]
        updated,matrix=orbit_camera(camera,yaw,pitch,center)
        output[role]=dict(matrix=matrix,position=updated['position'],scale=512,camera=updated)
    return output


def joint_calibrate(cameras, training_tracks, extent, boundary=None, center=None):
    """No held-out coordinates accepted by this interface.

    Boundary entries are fixed visible 3D contour samples and a source signed
    distance map from training cardinals only. This is a one-way contour proxy;
    final silhouettes must be rendered and checked independently.
    """
    if not np.isfinite(extent) or extent<=0:raise ValueError('Positive head extent required.')
    allowed={'front','left','right'}
    if not allowed<=set(cameras):raise ValueError('All three training cameras required.')
    training_cameras={r:cameras[r] for r in ('front','left','right')}
    if len(training_tracks)<3:return dict(accepted=False,reason='At least three explicit feature identities required.')
    for observations in training_tracks.values():
        roles=[o['role'] for o in observations]
        if not set(roles)<=allowed or 'front' not in roles or len(set(roles))!=len(roles) or len(roles)<2:
            raise ValueError('Only distinct training cardinals with frontal observations allowed.')
        if any(np.asarray(o['pixel']).shape!=(2,) or not np.isfinite(o['pixel']).all() or np.any(np.asarray(o['pixel'])<0) or np.any(np.asarray(o['pixel'])>511) for o in observations):
            raise ValueError('Finite in-image training observations required.')
    boundary=boundary or {}
    if not set(boundary)<=allowed:raise ValueError('Reserved silhouettes cannot enter joint calibration.')
    for item in boundary.values():
        if np.asarray(item['points']).ndim!=2 or np.asarray(item['points']).shape[1]!=3 or not len(item['points']) or not np.isfinite(item['points']).all() or np.asarray(item['distance']).shape!=(512,512) or not np.isfinite(item['distance']).all():
            raise ValueError('Finite contour samples and a 512px source distance map required.')
    initial_views=propagated_views(training_cameras,np.zeros(4),center);labels=list(training_tracks);initial_points=[]
    for label in labels:
        fit=fit_free_feature(initial_views,training_tracks[label])
        if not fit.get('accepted'):return dict(accepted=False,reason='Unstable training triangulation: '+label)
        initial_points.append(fit['point'])
    initial_points=np.asarray(initial_points);limit=extent*.2
    def decode(parameters):return propagated_views(training_cameras,parameters[:4],center),initial_points+parameters[4:].reshape(-1,3)*limit
    def data_residual(parameters):
        views,points=decode(parameters)
        return np.concatenate([(project_pixels([points[i]],views[o['role']]['matrix'])[0]-o['pixel'])/2 for i,label in enumerate(labels) for o in training_tracks[label]])
    def residual(parameters):
        rows=[data_residual(parameters),parameters[:4],parameters[4:]*.25]
        if boundary:
            views,_=decode(parameters)
            for role,item in boundary.items():
                pixel=project_pixels(item['points'],views[role]['matrix'])
                sampled=map_coordinates(item['distance'],[pixel[:,1],pixel[:,0]],order=1,mode='constant',cval=32)
                rows.append(sampled/4/max(1,np.sqrt(len(pixel))))
        return np.concatenate(rows)
    initial=np.zeros(4+3*len(labels));before=data_residual(initial)
    fit=least_squares(residual,initial,bounds=(-1,1),loss='soft_l1',f_scale=1.,max_nfev=180,ftol=1e-8,xtol=1e-8,gtol=1e-8)
    parameters=fit.x;views,points=decode(parameters);after=data_residual(parameters)
    # Inspect identifiability of image data alone, without artificial prior rows.
    step=1e-5
    columns=[]
    for i in range(len(parameters)):
        upper=parameters.copy();lower=parameters.copy();upper[i]=min(1,upper[i]+step);lower[i]=max(-1,lower[i]-step)
        columns.append((data_residual(upper)-data_residual(lower))/(upper[i]-lower[i]))
    jacobian=np.column_stack(columns)
    singular=np.linalg.svd(jacobian,compute_uv=False);rank=int(np.linalg.matrix_rank(jacobian,tol=max(jacobian.shape)*singular[0]*1e-8))
    return dict(accepted=bool(fit.success),optimizer_success=bool(fit.success),message=str(fit.message),evaluations=int(fit.nfev),
        parameters=parameters[:4].tolist(),lateral_degrees=(parameters[:4]*[8,6,8,6]).tolist(),
        points={label:points[i].tolist() for i,label in enumerate(labels)},initial_points={label:initial_points[i].tolist() for i,label in enumerate(labels)},
        training_rms_before_pixels=float(np.sqrt(np.mean(before**2))*2),training_rms_after_pixels=float(np.sqrt(np.mean(after**2))*2),
        data_rank=rank,unknowns=len(parameters),data_singular_values=singular.tolist(),data_condition=float(singular[0]/max(singular[-1],1e-12)),
        prior_dependent=bool(rank<len(parameters)),point_offset_bound_relative=.2,point_offsets_normalized=parameters[4:].reshape(-1,3).tolist(),
        uses_training_contours=bool(boundary),frontal_camera_fixed=True,validation_coordinates_used=False,
        orbit_center=None if center is None else np.asarray(center).tolist(),
        limitation='Numerical convergence is not calibration acceptance. Sparse drawing observations, bounded priors and one-way contour samples do not certify physical pose or anatomy.')
