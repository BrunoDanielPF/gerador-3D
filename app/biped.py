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
    indices=np.argsort(-matrix,axis=1)[:,:4]
    values=np.take_along_axis(matrix,indices,axis=1)
    return indices,values/values.sum(axis=1,keepdims=True)
