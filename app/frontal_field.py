"""Single frontal owner on an elliptical head surface in normalized Y-up space."""
import numpy as np
from scipy.ndimage import map_coordinates
from .vehicle_structure import select_road_wheels


def frontal_field(mesh,front,views):
    if not all(len(select_road_wheels(views.get(side,[])))==2 for side in ('left','right')):
        return None
    heads = {}
    for role in ('front','left','right'):
        candidates=[v for v in views[role] if v['label']=='a head' and v['score']>=.38]
        if not candidates:
            return None
        heads[role]=np.asarray(max(candidates,key=lambda item:item['score'])['box'])
    if front.size!=(512,512):
        raise ValueError('Expected prepared 512px reference')
    x0,y0,x1,y1=heads['front']
    w,h=x1-x0,y1-y0
    if not (50<w<220 and 50<h<200 and y1<256):
        return None
    _,top,_,bottom=front.getchannel('A').getbbox()
    coords=mesh.vertices
    pixels=top+(mesh.bounds[1,1]-coords[:,1])*(bottom-top)/mesh.extents[1]
    band=coords[(pixels>y0+h*.35)&(pixels<y0+h*.68)]
    if len(band)<12:
        return None
    lo,hi=np.percentile(band,[2,98],axis=0)
    center=(lo+hi)/2
    radii=(hi-lo)/2
    if min(radii[0],radii[2])<.05*mesh.extents.max():
        return None
    ref=np.asarray(front.convert('RGB'),float)/255
    patch = ref[int(y0+.43*h):int(y0+.74*h),int(x0+.13*w):int(x0+.87*w)]
    cheek = np.percentile(patch,72,axis=(0,1))
    def paint(points,colors):
        py=top+(mesh.bounds[1,1]-points[:,1])*(bottom-top)/mesh.extents[1]
        theta=np.arctan2((points[:,0]-center[0])/radii[0],(points[:,2]-center[2])/radii[2])
        t=(py-y0)/h
        fade=np.clip(np.minimum.reduce([(t-.16)*12,(1.02-t)*12,(2.03-np.abs(theta))*4]),0,1)
        side = np.clip((np.abs(theta)-.42)*2,0,1)
        fade *= np.clip(np.minimum(t-.19-.035*side,1.01-.07*side-t)*14,0,1)
        use=fade>0
        out=colors.copy()
        px=(x0+x1)/2+w*.42*theta[use]
        sample=np.column_stack([map_coordinates(channel,[py[use],px],order=1) for channel in ref.transpose(2,0,1)])
        edge = np.minimum(np.minimum((t[use]-.32)*3,(.89-t[use])*3),1)
        mix = np.clip((np.abs(theta[use])-.54-.33*edge-.26*np.clip(1-np.abs(t[use]-.70)*7,0,1))*6,0,1)
        alpha=map_coordinates(np.asarray(front.getchannel('A'),float)/255,[py[use],px],order=1)
        mix=np.maximum(mix,1-alpha)
        sample += mix[:,None]*(cheek-sample)
        out[use]+=fade[use,None]*(sample-out[use])
        return out
    return paint
