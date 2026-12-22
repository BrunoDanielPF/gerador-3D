"""Compare UV coordinate conventions on identical E03 masters and LOD UVs."""
from experiment_master_atlas import (ROOT, CASES, ROLES, RESERVED, Image, SurfaceRenderer,
    MasterAtlasSampler, np, json, sha, save, trimesh, binary_erosion, board, rgba_image)
from app.texturing import rasterize_uv
from scipy.ndimage import distance_transform_edt


class FrozenFallback:
    def __init__(self,colors):
        self.colors=colors

    def sample_surface(self,points,normals):
        assert len(points)==len(self.colors)
        return self.colors


def render(mesh,mats):
    rr=SurfaceRenderer(mesh)
    try:
        return {r:rr.render(mats[r],512) for r in ROLES}
    finally:
        rr.close()


def main():
    root=ROOT/'data/experiments/master-atlas-v1'
    dest=ROOT/'docs/images/atlas-centers'
    dest.mkdir(exist_ok=True)
    results={}
    for case,ident in CASES.items():
        stage=json.loads((ROOT/'data/experiments/stage-quality-v4'/case/'report.json').read_text())
        if any(sha(ROOT/p)!=d for p,d in stage['input_sha256'].items()):
            raise ValueError('Source drift')
        mats={r:np.asarray(m) for r,m in stage['fixed_matrices'].items()}
        refs={r:Image.open(ROOT/'data/models'/ident/'references'/f'{r}.png').convert('RGBA') for r in ROLES}
        path=root/case/'master/model.glb'
        master=trimesh.load(path,force='mesh',process=False)
        truth=render(master,mats)
        report=results[case]=dict(master=sha(path),lods={})
        for level,filename in enumerate(('model.glb','model-lod1.glb','model-lod2.glb')):
            path=root/case/'master_transfer'/filename
            lod=trimesh.load(path,force='mesh',process=False)
            pixels=np.array(lod.visual.material.baseColorTexture.convert('RGB'))[::-1].copy()
            pos,norm=rasterize_uv(lod,lod.faces,lod.visual.uv,np.arange(len(lod.vertices)),len(pixels))
            occupied=pos[:,:,3]>.5
            distance,nearest=distance_transform_edt(~occupied,return_indices=True)
            edge=(~occupied)&(distance<=8)
            sampler=MasterAtlasSampler(master,FrozenFallback(pixels[occupied]/255),master.extents.max()*.02)
            variants={}
            for mode in ('old','center'):
                sampler.texel_centers=mode=='center'
                color=sampler.sample_surface(pos[occupied,:3],norm[occupied,:3])
                tex=pixels.copy()
                tex[occupied]=np.clip(color*255,0,255).astype('uint8')
                tex[edge]=tex[nearest[0][edge],nearest[1][edge]]
                lod.visual.material.baseColorTexture=Image.fromarray(tex[::-1])
                variants[mode]=render(lod,mats)
            metrics={}
            for r in ROLES:
                metrics[r]={}
                for key,target in [('atlas',truth[r]),('drawing',np.asarray(refs[r])/255)]:
                    mask=binary_erosion((target[:,:,3]>.5)&(variants['old'][r][:,:,3]>.5),iterations=2)
                    metrics[r][key]=[float(np.abs(v[r][mask,:3]-target[mask,:3]).mean()) for v in variants.values()]
            report['lods'][level]=dict(source=sha(path),resolution=len(pixels),metrics=metrics,
                coverage=sampler.last_report['transferred_fraction'])
            print(case,level,[(key,np.mean([metrics[r][key] for r in RESERVED],axis=0)) for key in ('atlas','drawing')],flush=True)
            if level==0:
                images={k:{r:rgba_image(a) for r,a in v.items()} for k,v in variants.items()}
                board(dest/(case+'.jpg'),[('reference','Mestre'),('old','Anterior'),('center','Centro do texel')],
                      ('front_left','back_right'),images,{r:rgba_image(a) for r,a in truth.items()})
            save(dest/'results.json',results)


if __name__=='__main__':
    main()
