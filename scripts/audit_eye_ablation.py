"""Ablate a second lateral stroke on frozen UVs. Experimental, assisted."""
from audit_eye_owner import (ROOT, CASES, Image, ImageDraw, SurfaceRenderer, load_paint_mesh,
                             np, json, sha, cv2)
from app.texturing import rasterize_uv
from app.asset_attributes import replace_base_color_texture
from scipy.spatial import cKDTree


def stroke(img, xy):
    x,y=xy
    dark=(img[:,:,:3].mean(2)<.32)&(img[:,:,3]>.9)
    _,labels,stats,centers=cv2.connectedComponentsWithStats(dark.astype('uint8'))
    choices=[]
    for k,(u,v,w,h,n) in enumerate(stats[1:],1):
        dist=np.linalg.norm(centers[k]-[x,y])
        if dist<=6 and 8<=n<=150 and w>=h and w<=26:
            choices.append((dist,k))
    if not choices:
        return None
    return labels==min(choices)[1]


def ablate(mesh, renderer, matrices, views):
    marks=[]
    front=renderer.render(matrices['front'],512,positions=True)
    extent=mesh.extents.max()
    trace={}
    for role in ('left','right'):
        for name,xy in views.get(role,{}).get('points',{}).items():
            if not name.startswith('eye'):
                continue
            mask=stroke(renderer.render(matrices[role],512),xy)
            if mask is None:
                continue
            pts=renderer.render(matrices[role],512,positions=True)[mask,:3]
            x,y=views['front']['points'][name]
            if front[y,x,3]<.5:
                continue
            gap=float(np.linalg.norm(pts-front[y,x,:3],axis=1).min()/extent)
            trace[role]=dict(pixels=len(pts),gap=gap)
            if gap>.03:
                marks.extend(pts)
    if not marks:
        return None,trace
    tex=np.array(mesh.visual.material.baseColorTexture.convert('RGB'))[::-1].copy()
    p,_=rasterize_uv(mesh,mesh.faces,mesh.visual.uv,np.arange(len(mesh.vertices)),len(tex))
    valid=p[:,:,3]>.5
    dist=np.full(valid.shape,np.inf)
    dist[valid]=cKDTree(marks).query(p[valid,:3],distance_upper_bound=.016*extent)[0]/extent
    change=dist<.006
    donors=(dist>.007)&(dist<.015)&(tex.mean(2)>100)
    if not donors.any() or not change.any():
        return None,trace
    ids=cKDTree(p[donors,:3]).query(p[change,:3],k=min(12,int(donors.sum())))[1]
    tex[change]=np.median(tex[donors][ids.reshape(change.sum(),-1)],axis=1)
    trace['texels']=int(change.sum())
    return Image.fromarray(tex[::-1]),trace


def main():
    annotations=json.loads((ROOT/'docs/annotations/head-landmarks-v1.json').read_text())['cases']
    dest=ROOT/'docs/images/eight-input'
    out=ROOT/'data/experiments/eye-ablation'
    out.mkdir(exist_ok=True,parents=True)
    sheet=Image.new('RGB',(784,40+5*156),'#202331')
    draw=ImageDraw.Draw(sheet)
    for i,label in enumerate(('Referência','LOD0','Sem marca lateral')):
        draw.text((160+224*i,12),label)
    results={}
    for case,ident in CASES.items():
        folder=ROOT/'data/models'/ident
        stage=json.loads((ROOT/'data/experiments/stage-quality-v4'/case/'report.json').read_text())
        if any(sha(ROOT/p)!=d for p,d in stage['input_sha256'].items()):
            raise ValueError('Source drift')
        views=annotations[case]['views']
        mesh=load_paint_mesh(folder/'model.glb')
        matrices={k:np.array(v) for k,v in stage['fixed_matrices'].items()}
        base=SurfaceRenderer(mesh)
        candidate=None
        try:
            texture,trace=ablate(mesh,base,matrices,views)
            results[case]=dict(trace=trace,scores={})
            if texture is not None:
                path=out/(case+'.glb')
                replace_base_color_texture(folder/'model.glb',path,texture)
                edited=load_paint_mesh(path)
                for a,b in ((mesh.vertices,edited.vertices),(mesh.faces,edited.faces),(mesh.visual.uv,edited.visual.uv)):
                    np.testing.assert_array_equal(a,b)
                candidate=SurfaceRenderer(edited)
            for i,r in enumerate(('front','front_left','front_right','left','right')):
                original=base.render(matrices[r],512)
                test=candidate.render(matrices[r],512) if candidate else original
                target=np.asarray(Image.open(folder/'references'/f'{r}.png').convert('RGBA'),dtype='f4')/255
                points=[p for k,p in views.get(r,{}).get('points',{}).items() if k.startswith('eye')]
                x,y=np.rint(np.mean(points,axis=0)).astype(int) if points else (256,256)
                crop=np.s_[y-36:y+36,x-56:x+56]
                mask=(target[...,3]>.99)&(original[...,3]>.5)
                def score(img):
                    return float(np.abs(img-target)[crop][mask[crop],:3].mean())
                results[case]['scores'][r]=[score(original),score(test)]
                if case=='cat':
                    row=40+i*156
                    draw.text((8,row+55),('Frente','3/4 esq.','3/4 dir.','Perfil esq.','Perfil dir.')[i])
                    for t,img in enumerate((target,original,test)):
                        tile=Image.fromarray(np.clip(img[crop]*255,0,255).astype('uint8')).resize((224,144))
                        sheet.paste(tile,(96+t*224,row),tile)
        finally:
            base.close()
            if candidate:
                candidate.close()
    sheet.save(dest/'eye-ablation.png')
    (dest/'eye-ablation.json').write_text(json.dumps(results,indent=2)+'\n')
    print({k:v['trace'] for k,v in results.items()})


if __name__=='__main__':
    main()
