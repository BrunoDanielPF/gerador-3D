"""Leave one oblique out. Recover missing texels using the remaining views."""
from audit_master_seams import (ROOT, CASES, ROLES, RESERVED, Image, np, json, sha, save,
    trimesh, board, rgba_image, rasterize_uv, distance_transform_edt, ReferenceSetSampler, measure)
from app.texturing import SurfaceRenderer


def compare():
    dest=ROOT/'docs/images/master-seven'
    dest.mkdir(exist_ok=True)
    results={}
    for case,ident in CASES.items():
        stage=json.loads((ROOT/'data/experiments/stage-quality-v4'/case/'report.json').read_text())
        if any(sha(ROOT/p)!=d for p,d in stage['input_sha256'].items()):
            raise ValueError('Source drift')
        mats={r:np.asarray(m) for r,m in stage['fixed_matrices'].items()}
        refs={r:Image.open(ROOT/'data/models'/ident/'references'/f'{r}.png').convert('RGBA') for r in ROLES}
        views={r:(refs[r],dict(stage['baseline_camera_records'][r],projection_enabled=True),mats[r]) for r in ROLES}
        path=ROOT/'data/experiments/master-atlas-v1'/case/'master/model.glb'
        mesh=trimesh.load(path,force='mesh',process=False)
        pos,norm=rasterize_uv(mesh,mesh.faces,mesh.visual.uv,np.arange(len(mesh.vertices)),1024,record_faces=True)
        mask=pos[:,:,3]>.5
        normals=norm[mask,:3]
        normals/=np.maximum(np.linalg.norm(normals,axis=1,keepdims=True),1e-8)
        sampler=ReferenceSetSampler(mesh,views)
        samples={r:(c,w) for r,c,w,_ in sampler.observations(pos[mask,:3],normals)}
        distance,nearest=distance_transform_edt(~mask,return_indices=True)
        edge=(~mask)&(distance<=8)
        def project(roles):
            color=np.tile(sampler.fallback,(len(normals),1))
            best=np.full(len(color),.0001)
            for r in roles:
                c,w=samples[r]
                update=w>best
                color[update]=c[update]
                best[update]=w[update]
            return color,best>.0001
        def draw(colors,r):
            tex=np.zeros(mask.shape+(3,))
            tex[mask]=colors
            tex[edge]=tex[nearest[0][edge],nearest[1][edge]]
            mesh.visual.material.baseColorTexture=Image.fromarray(np.uint8(np.clip(tex[::-1],0,1)*255))
            rr=SurfaceRenderer(mesh)
            try:
                return rr.render(mats[r],512)
            finally:
                rr.close()
        base,valid=project([r for r in ROLES if r not in RESERVED])
        images={'base':{},'candidate':{}}
        report=results[case]=dict(master=sha(path),missing=int((~valid).sum()),scores={},coverage={})
        for r in RESERVED:
            fill,ok=project([v for v in RESERVED if v!=r])
            fill[valid]=base[valid]
            frames=[draw(base,r),draw(fill,r)]
            report['scores'][r]=measure(refs[r],frames)
            report['coverage'][r]=int((ok&~valid).sum())
            for key,frame in zip(images,frames):
                images[key][r]=rgba_image(frame)
        print(case,report['coverage'],flush=True)
        board(dest/(case+'.jpg'),[('reference','Referência'),('base','4 vistas'),('candidate','7 vistas')],
              RESERVED,images,refs)
        save(dest/'results.json',results)


if __name__=='__main__':
    compare()
