from study_region_shape import RUN, ROOT, json, trimesh
from measure_biped import measure
from app.biped import accessory_weights
from scipy.ndimage import map_coordinates
import numpy as np

prior=RUN.parent/'paint-detail-v1'
rig=json.loads((RUN/'packaged/fisher/plan.json').read_text())['rig']


def regions(xyz):
    return {k:v>.90 for k,v in accessory_weights(xyz,rig).items()}


def seams(path):
    # Sample the same physical point on both UV islands of a cut edge.
    m=trimesh.load(path,force='mesh',process=False)
    texture=np.asarray(m.visual.material.baseColorTexture.convert('RGB'),float)
    _,keys=np.unique(m.vertices,axis=0,return_inverse=True)
    edges=m.edges
    ids=keys.reshape(-1)[edges]
    edges=edges[np.arange(len(edges))[:,None],np.argsort(ids,axis=1)]
    _,pairs,count=np.unique(np.sort(ids,axis=1),axis=0,return_inverse=True,return_counts=True)
    assert np.all(count==2)
    a,b=edges[np.argsort(pairs.reshape(-1))].reshape(-1,2,2).transpose(1,0,2)
    use=(a!=b).any(1)
    a,b=a[use],b[use]
    uv=m.visual.uv
    def colors(e):
        u,v=uv[e].mean(axis=1).T
        coords=[(1-v)*texture.shape[0]-.5,u*texture.shape[1]-.5]
        return np.column_stack([map_coordinates(c,coords,order=1) for c in texture.transpose(2,0,1)])
    delta=abs(colors(a)-colors(b)).mean(axis=1)
    track,front,back,y,radius,thickness=json.loads((RUN/'packaged/cat/plan.json').read_text())['fit']['parameters']
    x,h,z=m.vertices[a].mean(axis=1).T
    wheels=(abs(x)>track-.6*thickness)&(np.hypot(h-y,np.minimum(abs(z-front),abs(z-back)))<radius)
    return dict(n=int(wheels.sum()),mean=float(delta[wheels].mean()),p95=float(np.quantile(delta[wheels],.95)),
                rest=float(delta[~wheels].mean()))


if __name__=='__main__':
    report={}
    for tag,game,cat in [('before',prior/'game-v2',prior/'production/cat/single-v2'),
                         ('after',RUN/'game',RUN/'cat/product')]:
        report[tag]=[]
        for level,file in enumerate(['model.glb','model-lod1.glb','model-lod2.glb']):
            frames=measure(game/f'fisher{level}.glb',regions)
            summary={key:max(f.get(key,0) for f in frames) for key in ['p99','ElbowR','Body','inverted']}
            summary['wheel']=seams(cat/file)
            report[tag].append(summary)
            print(tag,level,summary)
    (RUN/'metrics.json').write_text(json.dumps(report,indent=2))
