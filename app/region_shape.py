"""Region-limited width/depth correction, with diagonal references reserved."""
import numpy as np
from PIL import Image
from .coherent_control import ANGLES
from .vehicle_structure import select_road_wheels

TRAIN=('front','back','left','right')
CHECK=tuple(r for r in ANGLES if r not in TRAIN)


def reference_profile(image,levels):
    alpha=np.asarray(image.convert('RGBA'))[:,:,3]>127
    y,x=np.where(alpha)
    if len(x)<100 or not np.ptp(x) or not np.ptp(y):
        raise ValueError('Invalid foreground')
    rows=np.rint(y.min()+levels*np.ptp(y)).astype(int)
    if not alpha[rows].any(1).all():
        raise ValueError('Disconnected outline')
    bounds=np.column_stack([alpha[rows].argmax(1),alpha.shape[1]-1-alpha[rows,::-1].argmax(1)])
    return (bounds-x.min())/np.ptp(x)


def sections(mesh,levels):
    # Interpolate intersections with triangle edges, independent of vertex density.
    v=mesh.vertices
    edges=mesh.edges
    t=(mesh.bounds[1,1]-v[:,1])/mesh.extents[1]
    a,b=edges.T
    use=(t[a]<t[b])&(t[a]<=levels[-1])&(t[b]>=levels[0])
    a,b=a[use],b[use]
    rows=[]
    for z in levels:
        mask=(t[a]<=z)&(t[b]>z)
        i,j=a[mask],b[mask]
        if not len(i):
            raise ValueError('Missing horizontal section')
        w=(z-t[i])/(t[j]-t[i])
        rows.append(v[i][:,[0,2]]*(1-w[:,None])+v[j][:,[0,2]]*w[:,None])
    return rows


def profiles(mesh,levels):
    slices=sections(mesh,levels)
    result={}
    for role,degrees in ANGLES.items():
        a=np.deg2rad(degrees)
        direction=np.array([np.cos(a),-np.sin(a)])
        xy=mesh.vertices[:,0]*direction[0]+mesh.vertices[:,2]*direction[1]
        points=[row@direction for row in slices]
        bounds=np.array([[v.min(),v.max()] for v in points])
        result[role]=(bounds-xy.min())/np.ptp(xy)
    return result


def cross_products(vertices,faces):
    a,b,c=vertices[faces].transpose(1,0,2)
    return np.cross(b-a,c-a)


def normal_agreement(old,candidate,faces):
    # Evaluate the same precision used by glTF position accessors.
    if not np.isfinite(candidate).all():
        return -1.
    new=cross_products(candidate.astype(np.float32).astype(float),faces)
    denom=np.linalg.norm(old,axis=1)*np.linalg.norm(new,axis=1)
    valid=denom>0
    if not valid.any() or np.any(~valid & (old!=new).any(1)):
        return -1.
    return float(((old[valid]*new[valid]).sum(axis=1)/denom[valid]).min())


def refine(mesh,references,views):
    def refuse(reason):
        return mesh,dict(applied=False,reason=reason)
    if not all(len(select_road_wheels(views.get(r,[])))==2 for r in ('left','right')):
        from .portrait import nose_volume
        return nose_volume(mesh,references,views)
    heads=[]
    for r in ('front','left','right'):
        candidates=[d for d in views.get(r,[]) if d['label']=='a head' and d['score']>=.38]
        if not candidates:
            return refuse('Unconfirmed head')
        with Image.open(references/(r+'.png')) as img:
            bounds=img.convert('RGBA').resize((512,512)).getchannel('A').getbbox()
            if not bounds:
                return refuse('Empty reference')
            _,top,_,bottom=bounds
        box=max(candidates,key=lambda d:d['score'])['box']
        heads.append((np.asarray(box)[[1,3]]-top)/(bottom-top))
    start,end=np.median(heads,axis=0)
    if not -.02<=start<.18 or not .20<end<.42 or end-start<.12:
        return refuse('Uncertain head extent')
    levels=np.linspace(max(0,start+.08*(end-start)),end-.08*(end-start),27)
    target={}
    for role in ANGLES:
        with Image.open(references/(role+'.png')) as image:
            target[role]=reference_profile(image,levels)
    base=profiles(mesh,levels)
    def width(p):
        return p[:,1]-p[:,0]
    v=np.array(mesh.vertices)
    t=(mesh.bounds[1,1]-v[:,1])/mesh.extents[1]
    def smooth(x):
        x=np.clip(x,0,1)
        return x*x*(3-2*x)
    fade=smooth((end-t)/(.34*(end-start)))*smooth((t-start+.045)/.08)
    from scipy.ndimage import gaussian_filter1d
    for axis,roles in [(0,('front','back')),(2,('left','right'))]:
        r=roles[0]
        scale=np.mean([width(target[k]) for k in roles],axis=0)/np.maximum(width(base[r]),.01)
        scale=gaussian_filter1d(np.clip(scale,.80,1.10),3)
        center=(base[r].mean(1)-.5)*mesh.extents[axis]*(1 if axis==0 else -1)+mesh.bounds[:,axis].mean()
        center=gaussian_filter1d(center,4)
        v[:,axis]+=fade*(v[:,axis]-np.interp(t,levels,center))*np.interp(t,levels,scale-1)
    if not np.array_equal(v[t>=end],mesh.vertices[t>=end]):
        raise ValueError('Protected body changed')
    # Backtrack before looking at diagonal scores. A single sliver may
    # constrain the step even if the deformation is smooth elsewhere.
    old=cross_products(mesh.vertices,mesh.faces)
    delta=v-mesh.vertices
    for strength in (1.,.85,.65,.50):
        candidate=mesh.vertices+strength*delta
        minimum=normal_agreement(old,candidate,mesh.faces)
        if minimum>=.3:
            v=candidate
            break
    else:
        return refuse('Fold risk')
    trial=mesh.copy()
    trial.vertices=v
    final=profiles(trial,levels)
    stats={}
    for r in ANGLES:
        stats[r]=dict(bounds=[float(abs(p[r]-target[r]).mean()) for p in (base,final)],
                      width=[float(abs(width(p[r])-width(target[r])).mean()) for p in (base,final)])
    before,after=np.mean([stats[r]['bounds'] for r in CHECK],axis=0)
    gain=1-after/max(before,1e-9)
    accept=bool(gain>=.10 and all(b<=a+.005 for a,b in [stats[r]['bounds'] for r in ANGLES]))
    report=dict(applied=accept,views=stats,gain=float(gain),cutoff=float(end),min_cos=minimum,strength=strength,
                protected_vertices=int((t>=end).sum()),max_shift=float(np.linalg.norm(v-mesh.vertices,axis=1).max()))
    if not accept:
        return mesh,report
    local,detail=fit_muzzle(mesh,trial,views,target,levels,final,references)
    if detail['applied']:
        adjusted=profiles(local,levels)
        updated={r:dict(bounds=[stats[r]['bounds'][0],float(abs(adjusted[r]-target[r]).mean())],
                        width=[stats[r]['width'][0],float(abs(width(adjusted[r])-width(target[r])).mean())])
                 for r in ANGLES}
        score=float(np.mean([updated[r]['bounds'][1] for r in CHECK]))
        if score<=after and all(b<=a+.005 for a,b in (x['bounds'] for x in updated.values())):
            trial=local
            report.update(views=updated,gain=float(1-score/max(before,1e-9)),
                          min_cos=detail['min_cos'],
                          max_shift=float(np.linalg.norm(local.vertices-mesh.vertices,axis=1).max()))
        else:
            detail.update(applied=False,reason='Global silhouette regression')
    report['muzzle']=detail
    return trial,report


def wheel_field(mesh,references,views,plan,size):
    """One side-specific owner per hub; blend only at the tire perimeter."""
    if plan.get('kind')!='wheels' or plan['fit']['rms_pixels']>6:
        return None
    from scipy.ndimage import map_coordinates
    track,front,back,y,radius,thickness=plan['fit']['parameters']
    if not np.isfinite([track,front,back,y,radius,thickness]).all() or min(track,radius,thickness)<=0:
        return None
    origin=mesh.bounds.mean(0)
    origin[1]=mesh.bounds[0,1]
    scale=size/mesh.extents.max()
    observations=[]
    for role,sign in [('left',1),('right',-1)]:
        wheels=select_road_wheels(views.get(role,[]))
        if len(wheels)!=2:
            return None
        wheels.sort(key=lambda w:sign*(w['box'][0]+w['box'][2]))
        with Image.open(references/(role+'.png')) as im:
            rgba=np.asarray(im.convert('RGBA').resize((512,512)),float)/255
        for z,item in zip((front,back),wheels):
            x0,y0,x1,y1=item['box']
            if not (0<=x0<x1<=512 and 0<=y0<y1<=512):
                return None
            observations.append((sign,z,rgba,(x0+x1)/2,(y0+y1)/2,(x1-x0)/2,(y1-y0)/2))

    def paint(points,colors):
        coords=(points-origin)*scale
        result=colors.copy()
        for sign,z,rgba,cx,cy,rx,ry in observations:
            u=-sign*(coords[:,2]-z)/radius
            v=(y-coords[:,1])/radius
            r=np.hypot(u,v)
            x=coords[:,0]*sign
            mask=(r<1)&(x>track-thickness*.6)
            if not mask.any():
                continue
            # Back-facing tire surfaces sample rubber instead of duplicating the emblem.
            k=np.clip((x[mask]-track)/(.44*thickness),0,1)
            xy=[cy+.95*ry*v[mask],cx+.95*rx*u[mask]]
            patch=np.column_stack([map_coordinates(c,xy,order=1) for c in rgba.transpose(2,0,1)])
            rubber=rgba[int(cy),int(cx+.81*rx),:3]
            mix=np.clip((1-r[mask])/.14,0,1)*np.clip((x[mask]-track+thickness*.6)/(.22*thickness),0,1)*patch[:,3]
            mix=mix*mix*(3-2*mix)
            rgb=rubber+k[:,None]*(patch[:,:3]-rubber)
            result[mask]+=mix[:,None]*(rgb-result[mask])
        return result
    return paint


def fit_muzzle(original,head,views,target,levels,base,references):
    # Only the forward envelope of both profiles contributes to depth.
    def skip(reason):
        return head,dict(applied=False,reason=reason)
    nose=[d for d in views['front'] if d['label']=='nose' and d['score']>=.18]
    if not nose:
        return skip('Missing nose')
    with Image.open(references/'front.png') as im:
        _,top,_,bottom=im.getchannel('A').getbbox()
    a,b,c,d=min(nose,key=lambda item:item['box'][1])['box']
    center=((b+d)/2-top)/(bottom-top)
    span=np.ptp(levels)
    if not levels[0]+.38*span<center<levels[-1] or abs((a+c)/2-256)>30:
        return skip('Off-center landmark')
    region=np.abs(levels-center)<.31*span
    left=target['left'][:,0]-base['left'][:,0]
    right=base['right'][:,1]-target['right'][:,1]
    if np.mean((left*right)[region]>0)<.8:
        return skip('Profiles disagree')
    from scipy.ndimage import gaussian_filter1d
    depth=gaussian_filter1d(np.clip((left+right)/2,-.045,.045),2)
    v=head.vertices
    t=(head.bounds[1,1]-v[:,1])/head.extents[1]
    z=(v[:,2]-head.bounds[0,2])/head.extents[2]
    def smooth(x):
        x=np.clip(x,0,1)
        return x*x*(3-2*x)
    weight=smooth(1-np.abs(t-center)/(.48*span))
    weight*=smooth((levels[-1]-t)/(.12*span))
    weight*=smooth((z-np.interp(t,levels,base['right'][:,1])+.18)/.15)
    shift=weight*np.interp(t,levels,depth)*head.extents[2]
    old=cross_products(original.vertices,original.faces)
    trial=head.copy()
    for step in (1.,.65,.4):
        xyz=v.copy()
        xyz[:,2]-=step*shift
        cosine=normal_agreement(old,xyz,original.faces)
        if cosine>=.3:
            break
    else:
        return skip('Fold risk')
    trial.vertices=xyz
    after=profiles(trial,levels)
    def errors(p,roles):
        return [float(np.abs(p[r][region,i]-target[r][region,i]).mean()) for r,i in roles]
    side=[errors(p,[('left',0),('right',1)]) for p in (base,after)]
    diag=[errors(p,[('front_left',0),('front_right',1)]) for p in (base,after)]
    accept=bool(np.mean(side[1])<.9*np.mean(side[0]) and np.mean(diag[1])<np.mean(diag[0])
                and np.max(np.subtract(diag[1],diag[0]))<.003)
    if accept:
        local,regions=refine_bands(original,trial,levels,target,after,views,references)
        if local is not trial:
            trial=local
            after=profiles(trial,levels)
            side[1]=errors(after,[('left',0),('right',1)])
            diag[1]=errors(after,[('front_left',0),('front_right',1)])
            cosine=normal_agreement(old,trial.vertices,original.faces)
    else:
        regions={}
    return (trial if accept else head),dict(applied=accept,side=side,diagonal=diag,regions=regions,
        max_shift=float(np.max(abs(trial.vertices[:,2]-head.vertices[:,2]))),min_cos=cosine)



def refine_bands(original,mesh,levels,target,current,views,references):
    """Fit independent depth residuals around confirmed eye and mouth strokes."""
    from .face_regions import detect_regions,strokes
    roles=('front','left','right')
    heads={r:max((d for d in views[r] if d['label']=='a head'),key=lambda d:d['score'])['box']
           for r in roles}
    images={}
    for r in roles:
        with Image.open(references/(r+'.png')) as im:
            images[r]=im.convert('RGBA')
    regions=detect_regions(images,heads)
    if not regions:
        return mesh,{}
    x,y,u,v=heads['front']
    eyes=regions['eyes']
    middle=(x+u)/2
    bands={'eyes':np.mean([(b+d)/2 for a,b,c,d in eyes])}
    mouth=[s for s in strokes(images['front'],heads['front'],.32)
           if s[0]<middle<s[2] and s[1]>bands['eyes'] and s[2]-s[0]>.095*(u-x)]
    if mouth:
        bands['mouth']=max(s[3] for s in mouth)-2
    _,top,_,bottom=images['front'].getchannel('A').getbbox()
    old=cross_products(original.vertices,original.faces)
    results={}
    for name,row in bands.items():
        center=(row-top)/(bottom-top)
        radius=.23*(v-y)/(bottom-top)
        band=abs(levels-center)<radius
        if band.sum()<3:
            continue
        left=target['left'][:,0]-current['left'][:,0]
        right=current['right'][:,1]-target['right'][:,1]
        residual=np.median(((left+right)/2)[band])
        if np.mean((left*right)[band]>0)<.8:
            continue
        xyz=mesh.vertices.copy()
        t=(mesh.bounds[1,1]-xyz[:,1])/mesh.extents[1]
        z=(xyz[:,2]-mesh.bounds[0,2])/mesh.extents[2]
        longitudinal=np.clip((z-np.interp(t,levels,current['right'][:,1])+.16)/.14,0,1)
        vertical=np.clip(1-((t-center)/radius)**2,0,1)**2
        vertical*=np.clip((levels[-1]-t)/radius,0,1)**2
        xyz[:,2]-=np.clip(residual,-.012,.012)*mesh.extents[2]*vertical*longitudinal**2
        if normal_agreement(old,xyz,original.faces)<.3:
            continue
        candidate=mesh.copy()
        candidate.vertices=xyz
        updated=profiles(candidate,levels)
        def error(p,roles):
            return float(np.mean([np.abs(p[r][band,i]-target[r][band,i]) for r,i in roles]))
        side=[error(p,[('left',0),('right',1)]) for p in (current,updated)]
        diag=[error(p,[('front_left',0),('front_right',1)]) for p in (current,updated)]
        apply=side[1]<side[0]*.98 and diag[1]<=diag[0]
        results[name]=dict(applied=apply,profiles=side,diagonal=diag)
        if apply:
            mesh,current=candidate,updated
    return mesh,results
