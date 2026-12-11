"""Smooth bounded axis scaling by height; geometric hypothesis, not anatomy."""
import numpy as np


def deform_height_bands(points,bounds,parameters):
    points=np.asarray(points,float);bounds=np.asarray(bounds,float);parameters=np.asarray(parameters,float)
    if points.ndim!=2 or points.shape[1]!=3 or bounds.shape!=(2,3) or parameters.shape!=(6,) or not np.isfinite(points).all() or not np.isfinite(bounds).all() or not np.isfinite(parameters).all() or np.any(np.abs(parameters)>.080001) or np.any(bounds[1]<=bounds[0]):raise ValueError('Finite points, positive bounds and six bounded band parameters required.')
    height=(points[:,1]-bounds[0,1])/(bounds[1,1]-bounds[0,1]);weights=np.exp(-.5*((height[:,None]-np.array([.18,.5,.82]))/.22)**2);weights/=weights.sum(1,keepdims=True)
    scales=1+weights@parameters.reshape(3,2);center=bounds.mean(0);output=points.copy()
    output[:,0]=center[0]+(points[:,0]-center[0])*scales[:,0];output[:,2]=center[2]+(points[:,2]-center[2])*scales[:,1]
    return output


def screen_shape(before,after,mesh_valid):
    roles=('front_left','back_left','back_right','front_right')
    if not mesh_valid or any(r not in before or r not in after for r in roles):return dict(accepted=False,reason='Valid mesh and four reserved views required.')
    gain=float(np.mean([before[r]['contour_pixels']-after[r]['contour_pixels'] for r in roles]));base=float(np.mean([before[r]['contour_pixels'] for r in roles]))
    stable=all(after[r]['iou']>=before[r]['iou']-.005 and after[r]['contour_pixels']<=before[r]['contour_pixels']*1.05 for r in before)
    accepted=bool(gain>=max(.2,base*.05) and stable)
    return dict(accepted=accepted,reserved_absolute_gain_pixels=gain,reserved_relative_gain=gain/max(base,1e-9),all_views_stable=bool(stable),reason='Reserved shape screen passed; isolated review only.' if accepted else 'Reserved gain or per-view stability failed.',global_promotion=False)
