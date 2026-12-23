"""Rigid skin with shared bind poses, separate from the static source."""
import numpy as np
import pygltflib as gl


def animate(source, output, parts, rig=None):
    doc = gl.GLTF2.load(str(source))
    data = bytearray(doc.binary_blob())

    def append(values, kind, component=gl.FLOAT, bounds=False):
        values = np.asarray(values,dtype='<f4' if component==gl.FLOAT else '<u2')
        data.extend(bytes(-len(data)%4))
        doc.bufferViews.append(gl.BufferView(buffer=0,byteOffset=len(data),byteLength=values.nbytes))
        data.extend(values.tobytes())
        acc = gl.Accessor(bufferView=len(doc.bufferViews)-1,componentType=component,count=len(values),type=kind)
        if bounds:
            acc.min = values.min(axis=0).tolist()
            acc.max = values.max(axis=0).tolist()
        doc.accessors.append(acc)
        return len(doc.accessors)-1

    names = ['Body',*sorted(parts)]
    offsets = [[0.,0.,0.]]+[parts[n]['pivot'] for n in names[1:]]
    bones = rig['bones'] if rig else {}
    names.extend(bones)
    offsets.extend(b['pivot'] for b in bones.values())
    first = len(doc.nodes)
    joints = list(range(first,first+len(names)))
    bind = []
    clip = gl.Animation(name='Motion',channels=[],samplers=[])
    times = append(np.linspace(0,2,9)[:,None],'SCALAR',bounds=True)
    doc.nodes[0].children.append(first)
    for index,(name,pos) in enumerate(zip(names,offsets)):
        if name not in bones:
            target = next(node for node in doc.nodes if node.name==name)
            primitive = doc.meshes[target.mesh].primitives[0]
            attributes = primitive.attributes
            acc = doc.accessors[attributes.POSITION]
            view = doc.bufferViews[acc.bufferView]
            if view.byteStride not in (None,12) or acc.componentType!=gl.FLOAT:
                raise ValueError('Expected packed float positions')
            xyz = np.frombuffer(data,dtype='<f4',count=3*acc.count,offset=(view.byteOffset or 0)+(acc.byteOffset or 0)).reshape(-1,3).copy()
            attributes.POSITION = append(xyz+pos,'VEC3',bounds=True)
            if rig and name=='Body':
                from .biped import weights
                joint_ids,values = weights(xyz,rig,names)
            else:
                joint_ids = np.tile([index,0,0,0],(acc.count,1))
                values = np.tile([1.,0,0,0],(acc.count,1))
            attributes.JOINTS_0 = append(joint_ids,'VEC4',gl.UNSIGNED_SHORT)
            attributes.WEIGHTS_0 = append(values,'VEC4')
            target.matrix = target.translation = None
            target.skin = 0
        inv = np.eye(4)
        inv[:3,3] = -np.asarray(pos)
        bind.append(inv.T.flatten())
        parent=bones.get(name,{}).get('parent','Body')
        local=(np.asarray(pos)-offsets[names.index(parent)]).tolist()
        children=[joints[i] for i,k in enumerate(names) if i and bones.get(k,{}).get('parent','Body')==name]
        doc.nodes.append(gl.Node(name='Bone'+name,translation=local,children=children))
        if index:
            spec = bones[name] if name in bones else parts[name]
            phase = np.linspace(0,1,9)
            if name.startswith('Wheel'):
                angles = 360*phase
            elif name=='Head' or name in bones:
                angles = spec['degrees']*np.sin(phase*2*np.pi)
            else:
                angles = spec['degrees']*np.sin(phase*np.pi)**2
            half = np.radians(angles)/2
            rotation = append(np.c_[np.sin(half)[:,None]*spec.get('axis',[1,0,0]),np.cos(half)],'VEC4')
            clip.channels.append(gl.AnimationChannel(sampler=len(clip.samplers),
                target=gl.AnimationChannelTarget(node=joints[index],path='rotation')))
            clip.samplers.append(gl.AnimationSampler(input=times,output=rotation,interpolation='LINEAR'))
    doc.animations = [clip]
    doc.skins = [gl.Skin(name='Components',joints=joints,skeleton=first,inverseBindMatrices=append(bind,'MAT4'))]
    doc.buffers[0].byteLength = len(data)
    doc.set_binary_blob(bytes(data))
    doc.save_binary(str(output))
