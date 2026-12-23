"""Single frontal owner on an elliptical head surface in normalized Y-up space."""
import numpy as np
from scipy.ndimage import map_coordinates
from .vehicle_structure import select_road_wheels


def frontal_field(mesh,front,views,images=None):
    if not all(len(select_road_wheels(views.get(side,[])))==2 for side in ('left','right')):
        from .portrait import portrait_field
        return portrait_field(mesh,front,views)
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
    eyes=sorted([d['box'] for d in views['front'] if d['label']=='eye'
                 and d['score']>=.20 and x0<d['box'][0]<d['box'][2]<x1
                 and y0<d['box'][1]<d['box'][3]<y1])
    from .face_regions import detect_regions,cheek_field
    regions=detect_regions(images,heads) if images else {}
    cheeks=cheek_field(images,heads,regions,cheek) if 'whiskers' in regions else None
    if len(eyes)!=2 and 'eyes' in regions:
        eyes=regions['eyes']
    anchor=None
    if len(eyes)==2:
        l,r=np.array(eyes).reshape(2,2,2).mean(axis=1)
        if abs(l[1]-r[1])<.06*h and .32*w<r[0]-l[0]<.72*w:
            for role in ('left','right'):
                evidence=views[role]
                if 'profiles' in regions:
                    evidence=evidence+[dict(label='eye',score=1.,box=regions['profiles'][role])]
                for det in evidence:
                    if det['label']!='eye' or det['score']<.22:
                        continue
                    a,b,c,d=heads[role]
                    u,v=np.reshape(det['box'],(2,2)).mean(axis=0)
                    ratio=(u-a)/(c-a) if role=='left' else (c-u)/(c-a)
                    if .15<ratio<.48 and abs((v-b)/(d-b)-(l[1]-y0)/h)<.12:
                        # Use a compromise between the frontal and profile
                        # bearings. Transfer the stroke only, keeping the muzzle fixed.
                        anchor=(l,r,np.arccos(1-2*ratio))
                        break
    if anchor:
        from scipy.ndimage import gaussian_filter, maximum_filter
        source=ref.copy()
        strokes=[]
        for box,eye in zip(eyes,anchor[:2]):
            a,b,c,d=box
            x,y=eye
            yy,xx=np.ogrid[:512,:512]
            area=(abs(xx-x)<.64*(c-a))&(abs(yy-y)<.85*(d-b))
            if area.sum()<12 or c-a>.24*w or d-b>.18*h:
                continue
            background=ref[area].mean(1)
            level=np.percentile(background,80)
            if level<.25:
                continue
            mask=gaussian_filter(area*np.clip((level-ref.mean(2)-.04)/.15,0,1),.55)
            if mask.max()<.55:
                continue
            skin=np.median(ref[area&(ref.mean(2)>=level-.03)],axis=0)
            ref+=maximum_filter(mask,3)[:,:,None]*(skin-ref)
            old=(x-(x0+x1)/2)/(.42*w)
            angle=np.sign(old)*np.clip(.55*abs(old)+.45*anchor[2],abs(old),abs(old)+.08)
            strokes.append((mask,angle,eye))
        if len(strokes)!=2:
            ref=source
            anchor=None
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
        if anchor:
            for mask,angle,eye in strokes:
                uv=[py[use],eye[0]+(theta[use]-angle)*w*(.43 if cheeks else .35)]
                stroke=map_coordinates(mask,uv,order=1)
                ink=np.column_stack([map_coordinates(c,uv,order=1) for c in source.transpose(2,0,1)])
                sample+=stroke[:,None]*(ink-sample)
        if cheeks:
            lateral=(points[use,0]-center[0])/radii[0]
            forward=(points[use,2]-center[2])/radii[2]
            cheeks(theta[use],py[use],sample,lateral,forward)
        out[use]+=fade[use,None]*(sample-out[use])
        return out
    paint.regions=regions
    paint.eye_anchor=anchor is not None
    return paint
