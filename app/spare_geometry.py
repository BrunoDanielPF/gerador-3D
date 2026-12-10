"""Experimental rear spare volume fitted to named images; Y-up, rear is -Z."""
import numpy as np
import trimesh
from scipy.optimize import least_squares
from app.solid_lod import closed_body_lod
from app.head_projection import project_pixels


def select_spare(items):
    candidates=[]
    for item in items:
        box=np.asarray(item['box']);w,h=box[2:]-box[:2];center=(box[:2]+box[2:])/2
        if 'wheel' in item['label'] and item['score']>=.4 and .5<w/max(1,h)<1.5 and .48*512<center[1]<.76*512:
            candidates.append(item)
    # Road wheels occur below the spare. Ambiguous overlapping detections are
    # not merged or silently treated as multiple independent observations.
    return min(candidates,key=lambda i:(i['box'][1]+i['box'][3])/2) if candidates else None


def spare_points(parameters,sections=96):
    x,y,z,radius,width=np.asarray(parameters,float);angles=np.arange(sections)*2*np.pi/sections
    return np.concatenate([np.column_stack([x+radius*np.cos(angles),y+radius*np.sin(angles),np.full(sections,z+side*width/2)]) for side in (-1,1)])


def projected_spare_box(parameters,matrix):
    points=project_pixels(spare_points(parameters),matrix)
    return np.r_[points.min(0),points.max(0)]


def fit_spare_volume(cameras,detections,initial,training_roles=('back','back_left')):
    observations={r:select_spare(detections.get(r,[])) for r in cameras}
    report=dict(accepted=False,automatic_application=False,training_roles=list(training_roles),
                assumptions=['Circular rigid spare','Axis parallel to vehicle rear','Box detections and camera fits are approximate','Hidden depth is inferred'])
    if any(observations.get(r) is None for r in ('back','back_left','back_right')):
        return None,dict(report,reason='Three unambiguous rear wheel detections required.')
    p=np.asarray(initial,float)
    if p.shape!=(5,) or not np.isfinite(p).all() or min(p[3:])<=0:raise ValueError('Invalid initial spare volume.')
    radius=p[3]
    low=p+[-radius*.6,-radius*.6,-radius*.6,-radius*.35,-p[4]*.7]
    high=p+[radius*.6,radius*.6,radius*.6,radius*.35,p[4]*1.3]
    def residual(parameters):
        values=[]
        for role in training_roles:
            values.extend((projected_spare_box(parameters,cameras[role])-observations[role]['box'])/512)
        # Weak depth prior prevents claiming exact thickness from stylized boxes.
        values.append((parameters[4]-p[4])/radius*.002)
        return np.asarray(values)
    result=least_squares(residual,p,bounds=(low,high),max_nfev=150)
    rows={}
    for role,item in observations.items():
        if item is None:continue
        predicted=projected_spare_box(result.x,cameras[role]);observed=np.asarray(item['box'])
        rows[role]=dict(observed=observed.tolist(),predicted=predicted.tolist(),rms_pixels=float(np.sqrt(np.mean((predicted-observed)**2))),
                        held_out=role not in training_roles)
    interior=bool(np.all(result.x>low+(high-low)*.005) and np.all(result.x<high-(high-low)*.005))
    accepted=bool(result.success and interior and all(r['rms_pixels']<8 for r in rows.values()))
    report.update(accepted=accepted,reason='Cross-view spare bounds passed.' if accepted else 'Spare fit requires review.',parameters=result.x.tolist(),
                  observations=rows,interior_solution=interior,optimizer_success=bool(result.success))
    return result.x,report


def spare_primitive(parameters,sections=32):
    return trimesh.util.concatenate(list(spare_parts(parameters,sections).values()))


def spare_parts(parameters,sections=32):
    x,y,z,radius,width=parameters
    tire=trimesh.creation.cylinder(radius=radius,height=width,sections=sections);tire.apply_translation([x,y,z]);tire.visual.vertex_colors=[104,64,43,255]
    hub=trimesh.creation.cylinder(radius=radius*.63,height=width*.08,sections=sections)
    hub.apply_translation([x,y,z-width*.54]);hub.visual.vertex_colors=[226,153,62,255]
    return dict(tire=tire,hub=hub)


def flatten_spare_junction(mesh,parameters,strength=.98):
    """Compress the fused rear bulge into a smooth local backing surface.

    The Z mapping remains monotonic (derivative >= 1-strength), preserving
    thickness instead of collapsing a closed bulge into a zero-thickness cap.
    Front surfaces, distant pieces and the protected lower strip stay fixed.
    This is a structural prior, not recovered image depth.
    """
    if not 0<=strength<1 or not mesh.is_watertight:raise ValueError('Closed source and bounded compression required.')
    parameters=np.asarray(parameters,float)
    if parameters.shape!=(5,) or not np.isfinite(parameters).all() or min(parameters[3:])<=0:raise ValueError('Invalid junction parameters.')
    x,y,z,radius,width=parameters;vertices=np.asarray(mesh.vertices);plane=z+width*.55
    dx=(vertices[:,0]-x)/(radius*1.42);dy=(vertices[:,1]-y-radius*.1)/(radius*1.42)
    distance=np.sqrt(dx*dx+dy*dy);t=np.clip((1-distance)/.27,0,1);weight=t*t*(3-2*t)
    bottom=y-radius*.98;fade=np.clip((vertices[:,1]-bottom)/(radius*.14),0,1);weight*=fade*fade*(3-2*fade)
    delta=weight*np.maximum(0,plane-vertices[:,2])*strength
    result=mesh.copy();edited=vertices.copy();edited[:,2]+=delta;result.vertices=edited
    if not result.is_watertight or not result.is_winding_consistent:raise ValueError('Junction compression lost source closure.')
    return result,dict(method='smooth bounded rear-depth compression',strength=strength,plane_z=float(plane),
        moved_vertex_fraction=float((delta>1e-10).mean()),maximum_displacement=float(delta.max()),
        topology_preserved=bool(np.array_equal(result.faces,mesh.faces)),front_and_lower_strip_protected=True)



def spare_lod_report(body, primitive, budgets=(8000,4000,2000),closed=False):
    """Audit the body and spare separately; a closed spare cannot mask body holes."""
    if not budgets or any(budget<=len(primitive.faces) for budget in budgets):
        raise ValueError('LOD budget must leave room for the body and spare.')
    rows=[]
    for budget in budgets:
        body_budget=budget-len(primitive.faces)
        if closed:reduced,cleanup=closed_body_lod(body,body_budget)
        else:reduced=body if len(body.faces)<=body_budget else body.simplify_quadric_decimation(face_count=body_budget)
        body_closed=bool(len(reduced.faces) and reduced.is_watertight and reduced.is_winding_consistent)
        spare_closed=bool(len(primitive.faces) and primitive.is_watertight and primitive.is_winding_consistent)
        count=len(reduced.faces)+len(primitive.faces)
        rows.append(dict(budget=budget,body_triangles=len(reduced.faces),candidate_triangles=count,
                         body_closed=body_closed,spare_closed=spare_closed,
                         passed=body_closed and spare_closed and count<=budget))
        if closed:rows[-1]['cleanup']=cleanup
    return rows


def remove_spare_volume(mesh,parameters,backplate=False,junction_panel=False):
    """Boolean removal kept separate from replacement for inspection."""
    source=mesh.copy();source.merge_vertices(merge_tex=True,merge_norm=True);source.fix_normals()
    if not source.is_watertight:raise ValueError('Spare replacement requires a closed body.')
    x,y,z,radius,width=parameters
    if junction_panel:
        # Local flat rear panel is an explicit structural prior. Its bottom
        # stops near the tire bottom to preserve the bumper below the wheel.
        # This is not a recovered hidden surface or a general vehicle repair.
        y0=y-radius*.97;y1=y+radius*1.22;plane=z+width*.55
        outside=float(source.bounds[0,2])-width
        cutter=trimesh.creation.box([radius*2.44,y1-y0,plane+width*.2-outside])
        cutter.apply_translation([x,(y0+y1)/2,(outside+plane+width*.2)/2])
        body=trimesh.boolean.difference([source,cutter],engine='manifold')
        panel=trimesh.creation.box([radius*2.441,y1-y0+1e-5,width*.8])
        panel.apply_translation([x,(y0+y1)/2,plane+width*.4])
        body=trimesh.boolean.union([body,panel],engine='manifold')
        if not body.is_watertight or len(body.faces)<len(source.faces)*.5:raise ValueError('Junction panel validation failed.')
        body.visual.vertex_colors=[178,190,207,255]
        return body
    cutter=trimesh.creation.cylinder(radius=radius*1.12,height=width*1.7,sections=64)
    cutter.apply_translation([x,y,z-width*.10])
    body=trimesh.boolean.difference([source,cutter],engine='manifold')
    if backplate:
        # Controlled alternative: restore a closed flat support behind the
        # inferred tire instead of leaving an exposed cylindrical cavity.
        # This is a body-shape prior, not a measured surface from the drawing.
        plate=trimesh.creation.cylinder(radius=radius*1.121,height=width,sections=64)
        plate.apply_translation([x,y,z+width*.98])
        body=trimesh.boolean.union([body,plate],engine='manifold')
    if not body.is_watertight or len(body.faces)<len(source.faces)*.5:raise ValueError('Spare removal changed too much of the body.')
    body.visual.vertex_colors=[178,190,207,255]
    return body
