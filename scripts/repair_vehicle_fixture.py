"""Controlled experiment: replace wheel volumes with symmetric mechanical parts.

Requires explicit wheel fit JSON. This is a reference-specific experiment, not
automatic vehicle detection. Every LOD rebuilds wheels instead of decimating them.
"""
import argparse,json,shutil,sys,time,uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np
import trimesh
from PIL import Image
from scipy.spatial import cKDTree
from app.mesh import godot_transform,collision_hull,package_asset
from app.structure import regular_wheel
from app.texturing import TextureBaker,pose_matrix

def wheel_parts(params,rear,side,sections):
    track,front,back,height,radius,width=params
    tire=regular_wheel(params,rear,side,sections)
    hub=trimesh.creation.cylinder(radius=radius*.62,height=.012,sections=sections)
    hub.apply_transform(trimesh.transformations.rotation_matrix(np.pi/2,[0,1,0]))
    center=np.array([side*(track+width/2+.007),height,back if rear else front]);hub.apply_translation(center)
    hub.visual.vertex_colors=[237,165,79,255]
    parts=[tire,hub]
    # Paw geometry stays legible on the invented opposite side, independently of projection.
    for dy,dz,r in [(-.035,0,.054),(.052,-.065,.023),(.080,-.024,.024),(.080,.026,.024),(.049,.067,.022)]:
        pad=trimesh.creation.cylinder(radius=r*(radius/.24),height=.003,sections=12)
        pad.apply_transform(trimesh.transformations.rotation_matrix(np.pi/2,[0,1,0]))
        pad.apply_translation(center+[side*.009,dy*(radius/.24),dz*(radius/.24)])
        pad.visual.vertex_colors=[117,62,31,255];parts.append(pad)
    return trimesh.util.concatenate(parts)

def main():
    p=argparse.ArgumentParser();p.add_argument('job');p.add_argument('--fit',type=Path,required=True);args=p.parse_args()
    parent=ROOT/'data/models'/str(uuid.UUID(args.job));old=json.loads((parent/'metadata.json').read_text(encoding='utf-8'))
    fit=json.loads(args.fit.read_text());params=np.array(fit['parameters']);job_id=str(uuid.uuid4());folder=ROOT/'data/models'/job_id;folder.mkdir()
    start=time.perf_counter();data=np.load(parent/'reconstruction.npz')
    raw=trimesh.Trimesh(data['vertices'],data['faces'],vertex_colors=data['colors'],process=False)
    transform=godot_transform(raw,old['size_m']);source=raw.copy();source.apply_transform(transform);source.fix_normals()
    print('Boolean body, watertight:',source.is_watertight,flush=True)
    # Remove a slightly enlarged wheel volume, clipped below the upper fender.
    cutters=[]
    for rear in (False,True):
        for side in (-1,1):
            cut_params=params.copy();cut_params[4]*=1.25;cut_params[5]=.65
            cylinder=regular_wheel(cut_params,rear,side,64)
            box=trimesh.creation.box([4,params[3]+params[4]*.86+2,4]);box.apply_translation([0,(params[3]+params[4]*.86-2)/2,0])
            cutters.append(trimesh.boolean.intersection([cylinder,box],engine='manifold'))
    body=trimesh.boolean.difference([source,*cutters],engine='manifold')
    print('Body after cut:',len(body.faces),body.is_watertight,flush=True)
    tree=cKDTree(source.vertices);basecolors=np.asarray(source.visual.vertex_colors)
    camera=old['reference_camera'];calibration=(camera,pose_matrix(camera['position'],camera['target'],(0,1,0),camera['fov']))
    # TextureBaker is coordinate-neutral when a calibrated Y-up camera is supplied.
    reference=Image.open(parent/'reference.png').convert('RGBA');lods=[];parts_report=[]
    for level,(budget,segments) in enumerate(((6000,32),(3000,24),(1500,16))):
        reduced=body.simplify_quadric_decimation(face_count=budget);reduced.visual.vertex_colors=basecolors[tree.query(reduced.vertices)[1]]
        parts=[reduced];records=[]
        for rear in (False,True):
            for side in (-1,1):
                part=wheel_parts(params,rear,side,segments);parts.append(part)
                records.append({'name':('rear' if rear else 'front')+('_left' if side<0 else '_right'),
                                'center':[side*params[0],params[3],params[2] if rear else params[1]],'radius':params[4],
                                'segments':segments,'triangles':len(part.faces)})
        assembly=trimesh.util.concatenate(parts);colors=np.asarray(assembly.visual.vertex_colors[:,:3],float)/255;sampler_tree=cKDTree(assembly.vertices)
        def sampler(points):return colors[sampler_tree.query(points)[1]]
        baker=TextureBaker(assembly,reference,sampler,1024,.95,calibration=calibration)
        name='model.glb' if level==0 else f'model-lod{level}.glb'
        textured=baker(assembly,name,folder);textured.export(folder/name,include_normals=True)
        lods.append(dict(file=name,triangles=len(textured.faces),vertices=len(textured.vertices),bytes=(folder/name).stat().st_size,**baker.last_stats))
        if level==0:
            hull=collision_hull(assembly);hull.export(folder/'collision.glb');parts_report=records
            assembly.export(folder/'model-high.glb')
    for name in ('source.png','reference.png','request.json'):shutil.copyfile(parent/name,folder/name)
    settings=old['settings'].copy();settings['name']='Experimento: rodas regulares por referência'
    metadata=dict(old,lods=lods,settings=settings,generation_seconds=round(time.perf_counter()-start,1),geometry_reused_from=args.job,
                  generator='Hunyuan cached body + constrained wheel fixture + visible reference projection',
                  stage='experimental manually guided wheel repair; rear texture still prior colors',
                  structure={'fit':fit,'wheels':parts_report,'separate_nodes':False,'automatic_detection':False},
                  source_triangles=len(body.faces),collision={'file':'collision.glb','type':'convex approximation','triangles':len(hull.faces)})
    (folder/'metadata.json').write_text(json.dumps(metadata,indent=2,ensure_ascii=False),encoding='utf-8')
    (folder/'GODOT.md').write_text('Experimento estático com rodas regulares. Marcações manuais, posições ocultas inferidas por simetria. Rodas ainda consolidadas na malha; sem animação. Traseira ainda usa cores aproximadas. Importar model.glb no Godot 4.',encoding='utf-8')
    job={'id':job_id,'name':settings['name'],'status':'completed','progress':100,'message':'Experimento de rodas concluído.','metadata':metadata,'url':'/models/'+job_id}
    (folder/'job.json').write_text(json.dumps(job,ensure_ascii=False),encoding='utf-8');package_asset(folder)
    (ROOT/'data/experiments/wheel-constraints/result.json').write_text(json.dumps({'id':job_id,'seconds':metadata['generation_seconds']}))
    print(json.dumps({'id':job_id,'seconds':metadata['generation_seconds'],'lods':lods},indent=2),flush=True)

if __name__=='__main__':main()
