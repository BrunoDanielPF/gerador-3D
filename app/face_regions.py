"""Independent facial evidence from connected strokes in prepared references."""
import numpy as np
from scipy.ndimage import label, find_objects, map_coordinates


def strokes(image, head, max_height=.17):
    pixels=np.asarray(image.convert('RGBA'))
    x,y,u,v=head
    w,h=u-x,v-y
    dark=(pixels[:,:,0]<105)&(pixels[:,:,3]>180)
    result=[]
    for row,col in find_objects(label(dark,np.ones((3,3)))[0]):
        a,b,c,d=col.start,row.start,col.stop,row.stop
        if x<a<c<u and y<b<d<v and .045*w<c-a<.24*w and .025*h<d-b<max_height*h:
            result.append((a,b,c,d))
    return result


def detect_regions(images,heads):
    for role in ('front','left','right'):
        if role not in images or role not in heads or images[role].size!=(512,512):
            return {}
        a,b,c,d=heads[role]
        if not (0<=a<c<=512 and 0<=b<d<=512):
            return {}
    x,y,u,v=heads['front']
    w,h=u-x,v-y
    marks=strokes(images['front'],heads['front'])
    pairs=[]
    for a in marks:
        for b in marks:
            if not (.32*h<a[1]-y<.65*h and a[2]<(x+u)/2<b[0]):
                continue
            if abs(a[1]-b[1])>.04*h or abs(sum(a[::2])+sum(b[::2])-2*(x+u))>.12*w:
                continue
            if not .32*w<b[0]-a[0]<.70*w or abs((a[2]-a[0])-(b[2]-b[0]))>.04*w:
                continue
            pairs.append((a,b))
    if len(pairs)!=1:
        return {}
    pair=pairs[0]
    sides={}
    for role in ('left','right'):
        a,b,c,d=heads[role]
        side=strokes(images[role],heads[role])
        def abscissa(box):
            mid=(box[0]+box[2])/2
            return (mid-a)/(c-a) if role=='left' else (c-mid)/(c-a)
        matches=[e for e in side if .15<abscissa(e)<.48
                 and abs((e[1]-b)/(d-b)-(pair[0][1]-y)/h)<.10
                 and .55<(e[2]-e[0])/(pair[0][2]-pair[0][0])<1.65]
        if not matches:
            return {}
        eye=min(matches,key=abscissa)
        lines=[s for s in side if eye[3]<=s[1]<eye[3]+.20*h
               and .05<abscissa(s)-abscissa(eye)<.28 and s[2]-s[0]>1.6*(s[3]-s[1])]
        sides[role]=(eye,sorted(lines,key=lambda box:box[1]))
    found=dict(eyes=list(pair),profiles={k:v[0] for k,v in sides.items()})
    if all(len(lines)==2 for _,lines in sides.values()):
        found['whiskers']={k:v[1] for k,v in sides.items()}
    return found


def cheek_field(images,heads,regions,skin):
    # Transfer each cheek from its own profile. Keep eyes, nose and mouth outside.
    patches=[]
    x0,_,x1,_=heads['front']
    for role,sign in [('left',1),('right',-1)]:
        lines=regions['whiskers'][role]
        a,b=np.array(lines).min(0)[:2]
        c,d=np.array(lines).max(0)[2:]
        rgba=np.asarray(images[role].convert('RGBA'),float)/255
        ref=skin+rgba[:,:,3:]*(rgba[:,:,:3]-skin)
        patches.append((sign,ref,(a+c)/2,b,c-a,d-b))
    def paint(theta,py,sample,lateral=None,forward=None):
        for sign,ref,cx,b,w,h in patches:
            dx=(sign*theta-1.04)*.42*(x1-x0)
            protrusion=np.clip((np.hypot(lateral,forward)-1.09)*10,0,1) if lateral is not None else 0
            dx*=1-.8*protrusion
            dy=py-.38*h*protrusion-np.mean([box[3] for box in regions['eyes']])
            erase=np.clip(np.minimum.reduce([(sign*theta-.68)*9,(1.95-sign*theta)*8,
                                              (dy+8)/3,(h+6-dy)/4]),0,1)
            sample+=erase[:,None]*(skin-sample)
            mask=(sign*theta>.68)&(abs(dx)<1.08*w)&(dy>=0)&(dy<h+5)
            if not mask.any():
                continue
            xx=dx[mask]
            yy=dy[mask]
            uv=[b+yy,cx+sign*xx]
            rgb=np.column_stack([map_coordinates(ch,uv,order=1) for ch in ref.transpose(2,0,1)])
            fade=np.clip(np.minimum.reduce([(1.08*w-abs(xx))/4,(yy+1)/2,(h+5-yy)/4]),0,1)
            sample[mask]+=fade[:,None]*(rgb-sample[mask])
    return paint
