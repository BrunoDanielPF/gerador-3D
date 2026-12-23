"""Sample actual GLB inverse binds, weights and clip keys on the deformable body."""
import numpy as np
from pygltflib import GLTF2
from scipy.spatial.transform import Rotation
import json
from pathlib import Path


def measure(path, regions=None):
    doc=GLTF2.load(str(path))
    blob=doc.binary_blob()
    def read(index):
        acc=doc.accessors[index]
        view=doc.bufferViews[acc.bufferView]
        dtype={5126:'<f4',5125:'<u4',5123:'<u2',5121:'u1'}[acc.componentType]
        return np.frombuffer(blob,dtype=dtype,offset=(view.byteOffset or 0)+(acc.byteOffset or 0),
                             count=acc.count*dict(VEC3=3,VEC4=4,MAT4=16,SCALAR=1)[acc.type]).reshape(acc.count,-1)
    body=next(n for n in doc.nodes if n.name=='Body')
    primitive=doc.meshes[body.mesh].primitives[0]
    xyz=read(primitive.attributes.POSITION).astype(float)
    ids=read(primitive.attributes.JOINTS_0)
    weights=read(primitive.attributes.WEIGHTS_0)
    np.testing.assert_allclose(weights.sum(1),1,atol=1e-6)
    tri=read(primitive.indices).reshape(-1,3)
    edges=np.vstack([tri[:,[i,(i+1)%3]] for i in range(3)])
    def distance(points):
        return np.linalg.norm(points[edges[:,0]]-points[edges[:,1]],axis=1)
    def normals(points):
        a,b,c=points[tri].transpose(1,0,2)
        return np.cross(b-a,c-a)
    lengths=distance(xyz)
    normal=normals(xyz)
    clip=doc.animations[0]
    rotations={c.target.node:Rotation.from_quat(read(clip.samplers[c.sampler].output)).as_matrix() for c in clip.channels}
    skin=doc.skins[0]
    inverse=read(skin.inverseBindMatrices).reshape(-1,4,4).transpose(0,2,1)
    parent={child:k for k in skin.joints for child in doc.nodes[k].children}
    frames=[]
    for frame in range(9):
        matrices={}
        for j in skin.joints:
            local=np.eye(4)
            local[:3,3]=doc.nodes[j].translation
            if j in rotations:
                local[:3,:3]=rotations[j][frame]
            matrices[j]=matrices[parent[j]]@local if j in parent else local
        transforms=np.array([matrices[j] for j in skin.joints])@inverse
        full=np.c_[xyz,np.ones(len(xyz))]
        result=np.einsum('ij,ijab,ib->ia',weights,transforms[ids],full)[:,:3]
        np.testing.assert_array_equal(np.isfinite(result),True)
        if frame==0:
            np.testing.assert_allclose(result,xyz,atol=1e-6)
        valid=lengths>1e-5
        ratio=distance(result)[valid]/lengths[valid]
        detail={}
        if regions:
            for label,mask in regions(xyz).items():
                selected=mask[edges].all(axis=1)[valid]
                if selected.any():
                    detail[label]=float(np.quantile(abs(ratio[selected]-1),.99))
        frames.append(dict(**detail,frame=frame,p99=float(np.quantile(abs(ratio-1),.99)),
            inverted=int((np.sum(normal*normals(result),axis=1)<0).sum()),
            max_shift=float(np.linalg.norm(result-xyz,axis=1).max())))
    return frames


if __name__=='__main__':
    import sys
    directory=Path(sys.argv[1])
    reports={p.stem:measure(p) for p in directory.glob('fisher*.glb')}
    assert len(reports)==3
    for k,v in reports.items():
        print(k,max(x['inverted'] for x in v),max(x['p99'] for x in v),max(x['max_shift'] for x in v))
    (directory/'stretch.json').write_text(json.dumps(reports,indent=2))
