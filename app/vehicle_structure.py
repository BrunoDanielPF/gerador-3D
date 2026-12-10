"""Constrained vehicle wheel hypothesis from two named side references."""
import numpy as np
import trimesh
from scipy.optimize import least_squares
from app.structure import project_points,wheel_ring,regular_wheel
from app.solid_lod import closed_body_lod

def select_road_wheels(items):
    candidates=[]
    for item in items:
        x0,y0,x1,y1=item['box'];w=x1-x0;h=y1-y0
        if 'wheel' in item['label'] and item['score']>=.35 and .005<w*h/512**2<.08 and .6<w/max(h,1)<1.6 and (y0+y1)/2>512*.60:
            candidates.append(item)
    candidates.sort(key=lambda x:x['score'],reverse=True);selected=[]
    for item in candidates:
        center=(np.array(item['box'][:2])+item['box'][2:])/2
        if all(np.linalg.norm(center-(np.array(other['box'][:2])+other['box'][2:])/2)>40 for other in selected):selected.append(item)
    return selected[:2] if len(selected)>=2 else []

def fit_vehicle_wheels(cameras,detections,width,size=2):
    observations=[]
    for role,side in (('left',1),('right',-1)):
        wheels=select_road_wheels(detections.get(role,[]))
        if len(wheels)!=2 or role not in cameras:return None,{'applied':False,'reason':'Two confident road wheels are required in both side views.'}
        wheels.sort(key=lambda d:(d['box'][0]+d['box'][2])*side)
        targets=[]
        for d in wheels:
            b=np.array(d['box']);targets.append(np.r_[(b[:2]+b[2:])/2,(b[2:]-b[:2])/2])
        observations.append((role,side,np.asarray(cameras[role]),np.array(targets)))
    tire_width=size*.08
    def residual(p):
        parameters=np.array([p[0],p[1],p[2],p[3],p[3],tire_width]);values=[]
        for _,side,matrix,targets in observations:
            for rear,target in zip((False,True),targets):
                ring=project_points(wheel_ring(parameters,rear,side),matrix,512)
                center=project_points([[side*(p[0]+tire_width/2),p[3],p[2] if rear else p[1]]],matrix,512)[0]
                values.extend((center-target[:2])/512);values.extend((np.ptp(ring,axis=0)/2-target[2:])/512)
        return values
    initial=[width*.43,size*.25,-size*.25,size*.115]
    bounds=([width*.28,size*.08,-size*.49,size*.065],[width*.48,size*.49,-size*.08,size*.19])
    result=least_squares(residual,initial,bounds=bounds,max_nfev=500)
    track,front,back,radius=result.x;params=np.array([track,front,back,radius,radius,tire_width]);rms=float(np.sqrt(np.mean(np.square(result.fun)))*512)
    report={'applied':rms<12,'reason':'Symmetric circular wheel fit passed.' if rms<12 else 'Wheel reprojection error is too large.',
            'rms_pixels':rms,'parameters':params.tolist(),'fixed_width':tire_width,
            'observations':{role:targets.tolist() for role,_,_,targets in observations},
            'assumptions':['equal circular radii','two symmetric axles','tires touch the existing ground plane','track constrained to body width','fixed tire width; hidden shape inferred']}
    return (params if report['applied'] else None),report

def remove_wheel_volumes(source,parameters):
    if not source.is_watertight:raise ValueError('Wheel repair needs a closed source body.')
    cutters=[];height=parameters[3];radius=parameters[4]
    bound=float(source.extents.max())*4;bottom=-bound/2
    for rear in (False,True):
        for side in (-1,1):
            p=parameters.copy();p[4]*=1.18;p[5]*=3.2
            cylinder=regular_wheel(p,rear,side,64)
            top=height+radius*.85
            box=trimesh.creation.box([bound,top-bottom,bound]);box.apply_translation([0,(top+bottom)/2,0])
            cutters.append(trimesh.boolean.intersection([cylinder,box],engine='manifold'))
    return trimesh.boolean.difference([source,*cutters],engine='manifold')

def constrained_vehicle_lod(body,parameters,budget,sections,body_reducer=None):
    if budget<356:raise ValueError('Regular wheels require at least 356 triangles per LOD.')
    sections=min(sections,max(8,(budget-100)//32))
    parts=[]
    for rear in (False,True):
        for side in (-1,1):
            tire=regular_wheel(parameters,rear,side,sections);parts.append(tire)
            track,front,back,height,radius,width=parameters
            hub=trimesh.creation.cylinder(radius=radius*.63,height=width*.075,sections=sections)
            hub.apply_transform(trimesh.transformations.rotation_matrix(np.pi/2,[0,1,0]))
            hub.apply_translation([side*(track+width/2+width*.04375),height,back if rear else front]);hub.visual.vertex_colors=[230,158,72,255];parts.append(hub)
    wheel_faces=sum(len(p.faces) for p in parts);target=max(100,budget-wheel_faces)
    reduced,closure=closed_body_lod(body,target,reducer=body_reducer)
    reduced.visual.vertex_colors=[183,123,62,255]
    result=trimesh.util.concatenate([reduced,*parts])
    result.vertex_attributes['_PART_ID']=np.concatenate([np.zeros(len(reduced.vertices),dtype='float32'),*[np.full(len(part.vertices),i+1,dtype='float32') for i,part in enumerate(parts)]])[:,None]
    return result,{'body_triangles':len(reduced.faces),'wheel_triangles':wheel_faces,'segments':sections,'body_closure':closure,'part_labels':{0:'body',1:'front_right_tire',2:'front_right_hub',3:'front_left_tire',4:'front_left_hub',5:'back_right_tire',6:'back_right_hub',7:'back_left_tire',8:'back_left_hub'}}

def make_wheel_builder(source,views,detections,size_m,preserve_thin_parts=False):
    from app.mesh import godot_transform
    from app.texturing import pose_matrix
    transform=godot_transform(source,size_m);inverse=np.linalg.inv(transform)
    world=source.copy();world.apply_transform(transform);world.fix_normals();cameras={}
    for role,(_,camera,_) in views.items():
        camera=camera.copy()
        eye=trimesh.transform_points([camera['position']],transform)[0];target=trimesh.transform_points([camera['target']],transform)[0]
        cameras[role]=pose_matrix(eye,target,(0,1,0),camera['fov'])
    parameters,report=fit_vehicle_wheels(cameras,detections,world.extents[0],size_m)
    if parameters is None:return None,report
    try:body=remove_wheel_volumes(world,parameters)
    except (ValueError,ImportError,RuntimeError) as error:return None,dict(report,applied=False,reason=str(error))
    body_reducer=None
    if preserve_thin_parts:
        from .thin_parts import ThicknessReducer
        body_reducer=ThicknessReducer(body)
    def builder(source,budget,level):
        mesh,stats=constrained_vehicle_lod(body,parameters,budget,(32,20,12)[level],body_reducer=body_reducer);mesh.apply_transform(inverse)
        builder.last_stats=stats;return mesh
    builder.last_stats={};report['scope']='Four road wheels; spare tire unchanged; static consolidated mesh'
    return builder,report
