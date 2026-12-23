"""Landmarks and local depth for upright portraits, independent of wheels."""
import numpy as np
from PIL import Image
from scipy.ndimage import map_coordinates
from .face_regions import strokes


def portrait(front,views):
    def best(role,label,threshold):
        candidates=[i for i in views.get(role,[]) if i['label']==label and i['score']>=threshold]
        return max(candidates,key=lambda i:i['score'])['box'] if candidates else None
    head=best('front','a head',.45)
    mouth=best('front','mouth',.28)
    if head is None or mouth is None or front.size!=(512,512):
        return None
    x,y,u,v=head
    w,h=u-x,v-y
    if not (36<w<210 and 36<h<190 and x<mouth[0]<mouth[2]<u and y+.5*h<mouth[1]<mouth[3]<v):
        return None
    eyes=[s for s in strokes(front,head) if s[3]-s[1]>1.1*(s[2]-s[0])
          and y+.2*h<s[1]<y+.50*h and s[3]<mouth[1]]
    if len(eyes)!=2:
        return None
    left,right=sorted(eyes)
    mid=(left[0]+left[2]+right[0]+right[2])/4
    if not (.22*w<right[0]-left[0]<.64*w and abs(left[1]-right[1])<.06*h
            and abs(mid-(mouth[0]+mouth[2])/2)<.08*w):
        return None
    profiles={role:best(role,'a head',.30) for role in ('left','right','front_left','front_right')}
    if not all(profiles.values()):
        return None
    return dict(eyes=[left,right],mouth=mouth,head=head,profiles=profiles)


def landmarks(mesh,front,views):
    marks=portrait(front,views)
    if not marks:
        return None
    l,r=marks['eyes']
    center=(l[0]+l[2]+r[0]+r[2])/4
    row=(l[1]+l[3]+r[1]+r[3])/4
    gap=(r[0]+r[2]-l[0]-l[2])/2
    base=marks['mouth'][1]
    if not .25*gap<base-row<1.1*gap:
        return None
    a,b,c,d=front.getchannel('A').getbbox()
    scale=(d-b-1)/mesh.extents[1]
    x=mesh.bounds[0,0]+(center-a)*mesh.extents[0]/(c-a-1)
    y=b+(mesh.bounds[1,1]-mesh.vertices[:,1])*scale
    band=(abs(mesh.vertices[:,0]-x)*scale<gap*.44)&(y>=row)&(y<=base)
    if band.sum()<20:
        return None
    tip=mesh.vertices[band][mesh.vertices[band,2].argmax()]
    if abs(tip[0]-x)*scale>.20*gap:
        return None
    return marks,center,row,gap,base,scale,b,tip


def portrait_field(mesh,front,views):
    fit=landmarks(mesh,front,views)
    if fit is None:
        return None
    marks,cx,eye,gap,base,scale,top,tip=fit
    ref=np.asarray(front.convert('RGB'),float)/255
    def paint(points,colors):
        x=(points[:,0]-tip[0])*scale
        y=top+(mesh.bounds[1,1]-points[:,1])*scale
        depth=(tip[2]-points[:,2])*scale
        # Confine frontal ownership to the bridge. Preserve brows, eyes,
        # beard, the smile and any surfaces behind the cheeks.
        blend=np.clip(np.minimum.reduce([(.35*gap-abs(x))/(.12*gap),
                  (y-eye+gap*.22)/(.18*gap),(base-y)/(.12*gap),
                  (.65*gap-depth)/(.19*gap)]),0,1)
        use=blend>0
        uv=[y[use],cx+x[use]]
        rgb=np.column_stack([map_coordinates(ch,uv,order=1) for ch in ref.transpose(2,0,1)])
        out=colors.copy()
        out[use]+=blend[use,None]*(rgb-out[use])
        return out
    paint.regions=marks
    return paint


def nose_volume(mesh,references,views,compare=None):
    """Compare nose relief relative to the bridge-to-lip chord in each view."""
    from .region_shape import sections,cross_products,normal_agreement
    from .coherent_control import ANGLES
    def skip(reason):
        return mesh,dict(applied=False,reason=reason)
    if not views.get('front') or not (references/'front.png').exists():
        return skip('Missing portrait')
    with Image.open(references/'front.png') as im:
        fit=landmarks(mesh,im,views)
    if not fit:
        return skip('No corroborated portrait')
    marks,cx,eye,gap,base,scale,top,tip=fit
    levels=(np.linspace(eye,base,17)-top)/(mesh.extents[1]*scale)
    def chord(z):
        return z-np.linspace(z[0],z[-1],len(z))
    targets={}
    for role,(x,y,u,v) in marks['profiles'].items():
        with Image.open(references/(role+'.png')) as im:
            alpha=np.asarray(im.getchannel('A'))>127
        rows=np.where(alpha)[0]
        if not rows.size:
            return skip('Empty profile')
        edges=[]
        for row in np.rint(rows.min()+levels*np.ptp(rows)).astype(int):
            if not y<=row<=v:
                return skip('Landmarks outside profile')
            pixels=np.flatnonzero(alpha[row])
            runs=np.split(pixels,np.where(np.diff(pixels)>1)[0]+1)
            runs=[r for r in runs if len(r)>.3*(u-x) and r[0]<(x+u)/2<r[-1]]
            if len(runs)!=1:
                return skip('Occluded profile')
            edges.append(-runs[0][0] if role.endswith('left') else runs[0][-1])
        targets[role]=chord(np.asarray(edges)/np.ptp(rows))
    def measure(surface):
        curves={}
        slices=sections(surface,levels)
        for role in targets:
            angle=np.radians(ANGLES[role])
            direction=np.array([np.cos(angle),-np.sin(angle)])*(-1 if role.endswith('left') else 1)
            values=[]
            for row in slices:
                area=row[abs(row[:,0]-tip[0])*scale<gap]
                if not len(area):
                    raise ValueError('Missing face section')
                values.append((area@direction).max())
            curves[role]=chord(np.array(values)/mesh.extents[1])
        return curves
    original=measure(mesh)
    if compare is not None:
        # Evaluate exported levels in the master frame, without refitting.
        height_px=mesh.extents[1]*scale
        return {label:{role:float(abs(curve-targets[role]).mean()*height_px)
                       for role,curve in measure(surface).items()}
                for label,surface in compare.items()}
    residual=np.array([targets[r]-original[r] for r in ('left','right')])
    delta=np.mean(residual,axis=0)
    if np.mean(np.sign(residual[0,2:-2])==np.sign(residual[1,2:-2]))<.65:
        return skip('Conflicting depth profiles')
    from scipy.ndimage import gaussian_filter1d
    height=mesh.extents[1]
    t=(mesh.bounds[1,1]-mesh.vertices[:,1])/height
    local=(mesh.vertices-tip)*scale/gap
    weight=np.clip(1-(local[:,0]/.4)**2,0,1)**2*np.clip(1+local[:,2]/.55,0,1)
    weight*=np.clip(1-((t-levels.mean())/(np.ptp(levels)/2))**2,0,1)**2
    candidate=mesh.copy()
    candidate.vertices[:,2]+=height*weight*np.interp(t,levels,gaussian_filter1d(np.clip(delta,-.008,.008),2))
    minimum=normal_agreement(cross_products(mesh.vertices,mesh.faces),candidate.vertices,mesh.faces)
    if minimum<.3:
        return skip('Fold risk')
    updated=measure(candidate)
    errors={r:[float(abs(c[r]-targets[r]).mean()*height*scale) for c in (original,updated)] for r in targets}
    gain=1-np.mean([errors[k][1] for k in ('left','right')])/max(1e-9,np.mean([errors[k][0] for k in ('left','right')]))
    accept=bool(gain>=.10 and all(b<=a for a,b in errors.values()))
    return (candidate if accept else mesh),dict(applied=accept,portrait=True,errors_px=errors,
        gain=float(gain),min_cos=minimum,cutoff=float(levels[-1]),protected_vertices=int((t>=levels[-1]).sum()))



def transfer_to_lod(master,adjusted,references,views):
    """Transfer accepted depth to existing UV corners, checking each LOD separately."""
    from scipy.spatial import cKDTree
    from .region_shape import cross_products,normal_agreement
    tree=cKDTree(master.vertices)
    delta=np.asarray(adjusted.vertices[:,2]-master.vertices[:,2])
    affected=master.vertices[delta!=0]

    def transfer(mesh):
        if not len(affected):
            return dict(applied=False,reason='No displacement')
        original=mesh.copy()
        original.vertices=mesh.vertices[:,[0,2,1]]*[1,1,-1]
        xyz=np.asarray(original.vertices)
        inside=((xyz>=affected.min(0))&(xyz<=affected.max(0))).all(axis=1)
        if not inside.any():
            return dict(applied=False,reason='Insufficient vertices')
        dist,idx=tree.query(xyz[inside],k=5)
        shift=np.average(delta[idx],axis=1,weights=1/(dist+1e-6))
        candidate=original.copy()
        candidate.vertices[inside,2]+=shift
        minimum=normal_agreement(cross_products(xyz,mesh.faces),candidate.vertices,mesh.faces)
        if minimum<.3:
            return dict(applied=False,reason='Fold risk')
        try:
            errors=nose_volume(master,references,views,compare={'before':original,'after':candidate})
        except ValueError:
            return dict(applied=False,reason='Unmeasurable section')
        if not isinstance(errors,dict):
            return dict(applied=False,reason='Missing landmarks')
        before,after=errors['before'],errors['after']
        accept=all(after[k]<=before[k]+1e-8 for k in before) and sum(after.values())<sum(before.values())-1e-5
        if accept:
            mesh.vertices[inside,1]-=shift
        return dict(applied=bool(accept),errors_px=errors,min_cos=minimum)
    return transfer
