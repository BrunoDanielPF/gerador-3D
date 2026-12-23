"""Generate optional Godot wrappers with moving collision proxies."""
import json
import shutil
from pathlib import Path
import numpy as np
import trimesh


def build_proxies(source, plan):
    from .biped import weights
    scene=trimesh.load(source,force='scene',process=False)
    rig=plan.get('rig')
    shapes={}
    def box(bone,low,high):
        size=high-low
        if np.min(size)<=0:
            raise ValueError('Empty collision proxy')
        shapes.setdefault(bone,[]).append(dict(center=((low+high)/2).tolist(),size=size.tolist()))
    for name in scene.graph.nodes_geometry:
        transform,key=scene.graph[name]
        v=trimesh.transform_points(scene.geometry[key].vertices,transform)
        lo,hi=v.min(0),v.max(0)
        if name=='Body' and rig:
            names=['Body',*rig['bones']]
            idx,_=weights(v,rig,names)
            for i,bone in enumerate(names):
                points=v[idx[:,0]==i]
                if len(points)<4:
                    raise ValueError('Insufficient support for '+bone)
                pivot=rig['bones'][bone]['pivot'] if i else [0,0,0]
                box(bone,*np.percentile(points-pivot,[2,98],axis=0))
        elif name=='Body' and 'cavity' in plan:
            w,h,d=plan['cavity']
            floor=plan['level']-h
            box(name,lo,np.array([hi[0],floor,hi[2]]))
            for axis,half in ((0,w/2),(2,d/2)):
                for sign in (-1,1):
                    start,end=lo.copy(),hi.copy()
                    start[1]=floor
                    if sign<0:
                        end[axis]=-half
                    else:
                        start[axis]=half
                    box(name,start,end)
        elif name.startswith('Wheel'):
            radius=plan['fit']['parameters'][4]
            shapes[name]=[dict(radius=radius,height=plan['fit']['parameters'][5],center=[0,0,0])]
        else:
            pivot=plan['pivots'].get(name,[0,0,0])
            box(name,lo-pivot,hi-pivot)
    return dict(shapes=shapes,cavity=plan.get('cavity'),hinge=plan['pivots'].get('Lid'))


def write_scene(folder, name, proxies):
    base=Path(name).stem
    shutil.copyfile(Path(__file__).with_name('motion_body.gd'),folder/'motion_body.gd')
    data=json.dumps(proxies,separators=(',',':'))
    (folder/(base+'.tscn')).write_text(f'''[gd_scene load_steps=3 format=3]

[ext_resource type="PackedScene" path="{name}" id="1_model"]
[ext_resource type="Script" path="motion_body.gd" id="2_script"]

[node name="Components" instance=ExtResource("1_model")]
script = ExtResource("2_script")
configuration = {data}
''',encoding='utf8')
