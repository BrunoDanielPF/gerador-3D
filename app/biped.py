"""Conservative bilateral rig for a standing biped with two separated legs."""
import numpy as np


def biped(mesh, neck, features):
    if not all(len(features.get(label,[]))>=2 for label in ('arm','leg','hand')):
        return None
    low = mesh.bounds[0,1]
    height = neck-low
    if height<=0:
        return None
    section=mesh.section([0,1,0],[0,low+.22*height,0])
    if section is None:
        return None
    legs=[]
    for ring in section.discrete:
        extent=np.ptp(ring,axis=0)
        if .065*height<extent[0]<.31*height and .05*height<extent[2]<.36*height:
            legs.append((ring.min(0)+ring.max(0))/2)
    if len(legs)!=2:
        return None
    legs.sort(key=lambda c:c[0])
    span=legs[1][0]-legs[0][0]
    if not .13*height<span<.39*height:
        return None
    middle=np.mean(legs,axis=0)
    band=mesh.vertices[np.abs(mesh.vertices[:,1]-low-.9*height)<.025*height]
    if len(band)<12:
        return None
    shoulder=float(np.percentile(np.abs(band[:,0]-middle[0]),85))*.78
    if not .12*height<shoulder<.27*height:
        return None
    bones={}
    for side,sign,leg in [('R',-1,legs[0]),('L',1,legs[1])]:
        for key,parent,x,y,z,angle in [
            ('Arm','Body',middle[0]+sign*shoulder,.89,middle[2],-3*sign),
            ('Elbow','Arm'+side,middle[0]+sign*shoulder*1.32,.71,middle[2],-4),
            ('Thigh','Body',leg[0],.51,leg[2],4*sign),
            ('Knee','Thigh'+side,leg[0],.29,leg[2],3)]:
            bones[key+side]=dict(parent=parent,pivot=list(map(float,[x,low+y*height,z])),degrees=angle)
    return dict(center=float(middle[0]),height=float(height),low=float(low),shoulder=shoulder,bones=bones)


def weights(vertices, rig, names):
    if rig.get("kind")=="passenger":
        from .passenger import weights as passenger_weights
        return passenger_weights(vertices,rig,names)
    x,y,_=vertices.T
    offset=x-rig['center']
    h=(y-rig['low'])/rig['height']
    def ramp(x):
        x=np.clip(x,0,1)
        return x*x*(3-2*x)
    arm=ramp((np.abs(offset)/rig['shoulder']-.60)/.86)*ramp((h-.30)/.21)
    elbow=ramp((.85-h)/.28)
    leg=(1-arm)*ramp((.65-h)/.29)
    knee=ramp((.43-h)/.28)
    left=ramp(.5+offset/(rig['height']*.25))
    matrix=np.zeros((len(vertices),len(names)))
    matrix[:,0]=1-arm-leg
    for side,portion in [('L',left),('R',1-left)]:
        for key,mass in [('Arm',arm*(1-elbow)),('Elbow',arm*elbow),('Thigh',leg*(1-knee)),('Knee',leg*knee)]:
            matrix[:,names.index(key+side)]=mass*portion
    for joint,blend in accessory_weights(vertices,rig).items():
        matrix*=1-blend[:,None]
        matrix[:,names.index(joint)]+=blend
    indices=np.argsort(-matrix,axis=1)[:,:4]
    values=np.take_along_axis(matrix,indices,axis=1)
    return indices,values/values.sum(axis=1,keepdims=True)


def locate_accessories(mesh, rig, observations, reference):
    from PIL import Image
    with Image.open(reference) as img:
        bounds=img.convert('RGBA').resize((512,512)).getchannel('A').getbbox()
        if not bounds:
            return
        left,top,right,bottom=bounds
    for item in observations['views']['front']:
        label=item['label']
        if label not in ('bag','fishing rod') or item['score']<=.25:
            continue
        if label in rig.get('accessories',{}) or sum(
            any(d['label']==label and d['score']>.25 for d in view)
            for view in observations['views'].values())<2:
            continue
        a,b,c,d=item['box']
        mid=((a+c)/2-left)/(right-left)-.5
        sign=1 if mid>0 else -1
        width=mesh.extents[0]/rig['height']
        lo,hi=(bottom-d)/(bottom-top),(bottom-b)/(bottom-top)
        if abs(mid)<.15 or not .20<lo<.41:
            continue
        if label=='fishing rod':
            if hi<.85 or (c-a)/(right-left)>.34:
                continue
        elif hi>.52 or hi-lo<.06:
            continue
        rig.setdefault('accessories',{})[label]=dict(sign=sign,
            inner=min(abs(a-left-(right-left)/2),abs(c-left-(right-left)/2))*width/(right-left),
            low=lo*mesh.extents[1]/rig['height'],high=hi*mesh.extents[1]/rig['height'])


def accessory_weights(vertices,rig):
    # Front observations define the lateral and vertical envelope. Depth
    # excludes the back of the jacket and the arm behind the prop.
    x,y,z=vertices.T/rig['height']
    def ramp(v):
        t=np.clip(v,0,1)
        return t*t*(3-2*t)
    result={}
    for label,box in rig.get('accessories',{}).items():
        side=box['sign']
        outer=x*side-box['inner']
        if label=='fishing rod':
            blend=ramp((outer+.035)/.045)*ramp((z-.025)/.07)*ramp((y-box['low']+.04)/.04)
            result['ElbowL' if side>0 else 'ElbowR']=blend
        else:
            blend=ramp((outer+.025)/.055)*ramp((z-.025)/.12)
            result['Body']=blend*ramp((y-box['low']+.05)/.07)*ramp((box['high']+.03-y)/.06)
    return result
