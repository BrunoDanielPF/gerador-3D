"""Paired experiment on E03 masters with fixed UVs and held-out diagonals."""
from audit_atlas_centers import (ROOT, CASES, ROLES, RESERVED, Image, np, json, sha, save,
    trimesh, binary_erosion, board, rgba_image, rasterize_uv, distance_transform_edt, render)
from app.atlas_seams import choose_sources
from app.reference_views import ReferenceSetSampler
from scipy.ndimage import sobel


def measure(ref,frames):
    target=np.asarray(ref)/255
    mask=binary_erosion((target[:,:,3]>.5)&(frames[0][:,:,3]>.5),iterations=2)
    def gradient(img):
        gray=img[:,:,:3].mean(axis=2)
        return np.hypot(sobel(gray,0),sobel(gray,1))/8
    g=gradient(target)
    return [dict(rgb=float(np.abs(img[mask,:3]-target[mask,:3]).mean()),
                 gradient=float(np.abs(gradient(img)-g)[mask].mean()),
                 detail=float(gradient(img)[mask].mean())) for img in frames]


def registered(sampler,points,normals):
    from app.reference_registration import register
    from scipy.ndimage import map_coordinates
    fields={}
    stats={}
    for role,image,_,_,depth in sampler.views:
        a,b=depth[:,:,3]>.5,image[:,:,3]>.5
        fields[role]=register(a,b)
        aligned=map_coordinates(b,np.indices(b.shape)+fields[role],order=0)
        stats[role]=dict(before=int((a!=b).sum()),after=int((a!=aligned).sum()),
                         maximum=float(np.linalg.norm(fields[role],axis=0).max()))
    return list(sampler.observations(points,normals,registration=fields)),stats


def main():
    import sys
    fill='--fill' in sys.argv
    align='--register' in sys.argv or fill
    title='Registro' if align else 'Vizinhança UV'
    dest=ROOT/'docs/images'/('master-registration' if align else 'master-seams')
    if fill:
        dest=dest.parent/'master-fill'
        title='Só lacunas'
    guarded='--guarded' in sys.argv
    geodesic='--geodesic' in sys.argv or guarded
    if geodesic:
        if align:
            raise ValueError('Run one experiment at a time')
        dest=dest.parent/'master-geodesic'
        title='Superfície'
    if guarded:
        dest=dest.parent/'master-guarded'
        title='Com validação'
    centers='--centers' in sys.argv
    if centers:
        if geodesic or align:
            raise ValueError('Run one experiment at a time')
        dest=dest.parent/'master-centers'
        title='Centro do pixel'
    dest.mkdir(exist_ok=True)
    from scipy.ndimage import uniform_filter
    from PIL import ImageDraw
    sheet=Image.new('RGB',(720,820),'#202331')
    draw=ImageDraw.Draw(sheet)
    for col,title in enumerate(('Referência','Peso por vista',title)):
        draw.text((138+col*192,12),title)
    results={}
    for case,ident in CASES.items():
        stage=json.loads((ROOT/'data/experiments/stage-quality-v4'/case/'report.json').read_text())
        if any(sha(ROOT/p)!=d for p,d in stage['input_sha256'].items()):
            raise ValueError('Source drift')
        mats={r:np.asarray(m) for r,m in stage['fixed_matrices'].items()}
        refs={r:Image.open(ROOT/'data/models'/ident/'references'/f'{r}.png').convert('RGBA') for r in ROLES}
        views={r:(refs[r],dict(stage['baseline_camera_records'][r],projection_enabled=True),mats[r])
               for r in ROLES if r not in RESERVED}
        path=ROOT/'data/experiments/master-atlas-v1'/case/'master/model.glb'
        mesh=trimesh.load(path,force='mesh',process=False)
        pos,norm=rasterize_uv(mesh,mesh.faces,mesh.visual.uv,np.arange(len(mesh.vertices)),1024,record_faces=geodesic)
        mask=pos[:,:,3]>.5
        normals=norm[mask,:3]
        normals/=np.maximum(np.linalg.norm(normals,axis=1,keepdims=True),1e-8)
        sampler=ReferenceSetSampler(mesh,views)
        observations=list(sampler.observations(pos[mask,:3],normals))
        colors=np.stack([o[1] for o in observations],axis=1)
        weights=np.stack([o[2] for o in observations],axis=1)
        if geodesic:
            labels,stats=weights.argmax(axis=1),{}
        elif align or centers:
            if centers:
                alternate=list(sampler.observations(pos[mask,:3],normals,pixel_centers=True))
                stats=dict(pixel_centers=True)
            else:
                alternate,stats=registered(sampler,pos[mask,:3],normals)
            labels=np.stack([o[2] for o in alternate],axis=1).argmax(axis=1)
        else:
            labels,stats=choose_sources(pos,normals,colors,weights,mesh.extents.max())
        distance,nearest=distance_transform_edt(~mask,return_indices=True)
        edge=(~mask)&(distance<=8)
        frames={}
        for key,ids in [('base',weights.argmax(axis=1)),('candidate',labels)]:
            if key=='base':
                original_valid=weights.max(axis=1)>.0001
                original_colors=colors[np.arange(len(ids)),ids]
            if (align or centers) and key=='candidate':
                colors=np.stack([o[1] for o in alternate],axis=1)
                weights=np.stack([o[2] for o in alternate],axis=1)
            tex=np.zeros(mask.shape+(3,))
            selected=colors[np.arange(len(ids)),ids]
            selected[weights.max(axis=1)<=.0001]=sampler.fallback
            if fill and key=='candidate':
                selected[original_valid]=original_colors[original_valid]
                stats['coverage']=dict(missing=int((~original_valid).sum()),filled=int(((~original_valid)&(weights.max(axis=1)>.0001)).sum()))
            if geodesic and key=='candidate':
                from app.geodesic_paint import complete
                faces=np.rint(norm[mask,3]-1).astype(int)
                selected,filled=complete(mesh,faces,original_valid,selected,validate=guarded)
                np.testing.assert_array_equal(selected[original_valid],original_colors[original_valid])
                stats=dict(missing=int((~original_valid).sum()),filled=int(filled.sum()))
            tex[mask]=selected
            tex[edge]=tex[nearest[0][edge],nearest[1][edge]]
            mesh.visual.material.baseColorTexture=Image.fromarray(np.uint8(np.clip(tex[::-1],0,1)*255))
            frames[key]=render(mesh,mats)
        scores={r:measure(refs[r],[f[r] for f in frames.values()]) for r in ROLES}
        results[case]=dict(master=sha(path),stats=stats,scores=scores)
        print(case,stats,flush=True)
        images={k:{r:rgba_image(a) for r,a in v.items()} for k,v in frames.items()}
        board(dest/(case+'.jpg'),[('reference','Referência'),('base','Peso por vista'),('candidate',title)],
              ('front_left','back_right'),images,refs)
        choices=[]
        for r in RESERVED:
            diff=np.abs(frames['base'][r]-frames['candidate'][r])[:,:,:3].mean(axis=2)
            score=uniform_filter(diff,48,mode='constant')[24:-24,24:-24]
            y,x=np.unravel_index(score.argmax(),score.shape)
            choices.append((float(score.max()),r,int(x),int(y)))
        _,role,x,y=max(choices)
        results[case]['crop']=[role,x,y]
        row=40+(len(results)-1)*195
        draw.text((6,row+75),('Pescador','Gato','Capivara','Baú')[len(results)-1]+'\n'+role)
        for col,img in enumerate((refs[role],images['base'][role],images['candidate'][role])):
            tile=img.crop((x,y,x+48,y+48)).resize((192,192),Image.Resampling.NEAREST)
            sheet.paste(tile,(130+col*194,row),tile)
        save(dest/'results.json',results)
    sheet.save(dest/'details.png')


if __name__=='__main__':
    main()
