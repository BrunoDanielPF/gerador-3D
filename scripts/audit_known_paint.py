"""Round trip on known textured geometry with four reserved cameras."""
from audit_master_seams import (ROOT, CASES, ROLES, RESERVED, Image, np, sha, save,
    trimesh, board, rgba_image, rasterize_uv, distance_transform_edt, ReferenceSetSampler, measure, render)
from app.coherent_control import known_cameras, CARDINALS
from app.geodesic_paint import complete


def project(sampler,points,normals,center):
    best=np.full(len(points),.0001)
    colors=np.tile(sampler.fallback,(len(points),1))
    for _,rgb,w,_ in sampler.observations(points,normals,pixel_centers=center):
        update=w>best
        colors[update]=rgb[update]
        best[update]=w[update]
    return colors,best>.0001


def main():
    import sys
    pattern='--pattern' in sys.argv
    dest=ROOT/'docs/images'/('known-pattern' if pattern else 'known-paint')
    dest.mkdir(exist_ok=True)
    results={}
    for case in CASES:
        path=ROOT/'data/experiments/master-atlas-v1'/case/'master/model.glb'
        mesh=trimesh.load(path,force='mesh',process=False)
        cameras=known_cameras(mesh)
        mats={r:cameras[r][1] for r in ROLES}
        pos,norm=rasterize_uv(mesh,mesh.faces,mesh.visual.uv,np.arange(len(mesh.vertices)),1024,record_faces=True)
        mask=pos[:,:,3]>.5
        if pattern:
            xyz=(pos[mask,:3]-mesh.bounds.mean(0))/mesh.extents.max()
            rgb=.5+.35*np.cos(2*np.pi*(xyz*2+[.2,.45,.75]))
            rgb[np.abs(np.sin(22*np.pi*(xyz[:,1]+.4*xyz[:,0])))<.18]=[.08,.11,.17]
            sheet=np.zeros(mask.shape+(3,),dtype='uint8')
            sheet[mask]=np.rint(rgb*255).astype('uint8')
            idx=distance_transform_edt(~mask,return_distances=False,return_indices=True)
            mesh.visual.material.baseColorTexture=Image.fromarray(sheet[idx[0],idx[1]][::-1])
        refs={r:rgba_image(a) for r,a in render(mesh,mats).items()}
        sampler=ReferenceSetSampler(mesh,{r:(refs[r],*cameras[r]) for r in CARDINALS})
        texture=np.asarray(mesh.visual.material.baseColorTexture.convert('RGB'))[::-1]/255.
        assert texture.shape==(1024,1024,3)
        truth=texture[mask]
        normals=norm[mask,:3]
        normals/=np.maximum(np.linalg.norm(normals,axis=1,keepdims=True),1e-8)
        old,seen=project(sampler,pos[mask,:3],normals,False)
        centered,valid=project(sampler,pos[mask,:3],normals,True)
        filled,changed=complete(mesh,np.rint(norm[mask,3]-1).astype(int),valid,centered)
        np.testing.assert_array_equal(filled[valid],centered[valid])
        variants=dict(base=old,center=centered,fill=filled)
        stats={}
        for group,subset in dict(common=seen&valid,missing=~valid,estimated=changed,
                                 unavailable=~(valid|changed)).items():
            stats[group]=dict(count=int(subset.sum()),mae={key:float(np.abs(c[subset]-truth[subset]).mean())
                if subset.any() else None for key,c in variants.items()})
        distance,nearest=distance_transform_edt(~mask,return_indices=True)
        edge=(~mask)&(distance<=8)
        frames={}
        for key,colors in variants.items():
            tex=np.zeros_like(texture)
            tex[mask]=colors
            tex[edge]=tex[nearest[0][edge],nearest[1][edge]]
            mesh.visual.material.baseColorTexture=Image.fromarray(np.uint8(np.clip(tex[::-1],0,1)*255))
            frames[key]=render(mesh,mats)
        scores={r:measure(refs[r],[f[r] for f in frames.values()]) for r in ROLES}
        images={k:{r:rgba_image(a) for r,a in v.items()} for k,v in frames.items()}
        board(dest/(case+'.jpg'),[('reference','Gabarito'),('base','Anterior'),('center','Centro do pixel'),
            ('fill','Centro e superfície')],('front_left','back_right'),images,refs)
        results[case]=dict(master=sha(path),stats=stats,scores=scores,order=list(variants))
        save(dest/'results.json',results)
        print(case,stats,flush=True)


if __name__=='__main__':
    main()
