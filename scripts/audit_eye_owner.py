"""Frozen LOD0 diagnostic. Only frontal points drive the paint pass."""
from benchmark_stage_quality import ROOT, CASES, Image, ImageDraw, SurfaceRenderer, load_paint_mesh, np, json
from experiment_projective_bands import sha
import cv2


def project(pos, matrix, surface, source, eyes, extent):
    world = pos[..., :3]
    clip = world @ matrix[:, :3].T + matrix[:, 3]
    uv = ((clip[..., :2] / np.where(clip[..., 3:] == 0, 1, clip[..., 3:])
           * [1,-1]+1)*256-.5).astype('f4')
    hit = cv2.remap(surface, uv, None, cv2.INTER_NEAREST)
    color = cv2.remap(source, uv, None, cv2.INTER_LINEAR)
    valid = ((hit[...,3]>.5) & (pos[...,3]>.5) & (color[...,3]>.99)
             & (np.linalg.norm(world-hit[...,:3],axis=2)<extent*.008))
    if not eyes:
        return color, np.zeros(valid.shape)
    spacing = np.linalg.norm(np.subtract(*eyes))
    distance = np.minimum.reduce([np.linalg.norm(uv-point,axis=2) for point in eyes])
    return color, valid*np.clip((.52-distance/spacing)/.18,0,1)


def main():
    annotations=json.loads((ROOT/'docs/annotations/head-landmarks-v1.json').read_text())['cases']
    dest=ROOT/'docs/images/eight-input'
    sheet=Image.new('RGB',(768,40+12*144),'#202331')
    draw=ImageDraw.Draw(sheet)
    for i,label in enumerate(('Referência','LOD0 atual','Projeção frontal')):
        draw.text((130+224*i,12),label)
    results={}
    for j,(case,ident) in enumerate(CASES.items()):
        folder=ROOT/'data/models'/ident
        stage=json.loads((ROOT/'data/experiments/stage-quality-v4'/case/'report.json').read_text())
        if any(sha(ROOT/p)!=d for p,d in stage['input_sha256'].items()):
            raise ValueError('Source drift')
        views=annotations[case]['views']
        eyes=[p for k,p in views.get('front',{}).get('points',{}).items() if k.startswith('eye')]
        mesh=load_paint_mesh(folder/'model.glb')
        matrices={k:np.array(v) for k,v in stage['fixed_matrices'].items()}
        renderer=SurfaceRenderer(mesh)
        def ref(r):
            path=folder/'references'/f'{r}.png'
            if r in views and sha(path)!=views[r]['reference_sha256']:
                raise ValueError('Reference drift')
            return np.asarray(Image.open(path).convert('RGBA'),dtype='f4')/255
        try:
            surface=renderer.render(matrices['front'],512,positions=True)
            source=ref('front')
            for i,r in enumerate(('front','front_left','front_right')):
                base=renderer.render(matrices[r],512)
                pos=renderer.render(matrices[r],512,positions=True)
                rgb,w=project(pos,matrices['front'],surface,source,eyes,mesh.extents.max())
                test=base.copy()
                test[:,:,:3]+=(rgb[:,:,:3]-base[:,:,:3])*w[:,:,None]
                target=ref(r)
                points=[p for k,p in views.get(r,{}).get('points',{}).items() if k.startswith('eye')]
                x,y=np.rint(np.mean(points,axis=0)).astype(int) if points else (256,256)
                crop=np.s_[y-36:y+36,x-56:x+56]
                row=40+(3*j+i)*144
                draw.text((4,row+50),('Pescador','Gato','Capivara','Baú')[j]+'\n'+('Frente','3/4 esq.','3/4 dir.')[i])
                for t,img in enumerate((target,base,test)):
                    tile=Image.fromarray(np.clip(img[crop]*255,0,255).astype('uint8')).resize((224,144))
                    sheet.paste(tile,(96+t*224,row),tile)
                mask=(target[...,3]>.99)&(base[...,3]>.5)
                def score(img):
                    return float(np.abs(img-target)[crop][mask[crop],:3].mean())
                results[case+'/'+r]=dict(before=score(base),after=score(test),affected=int((w>0).sum()))
        finally:
            renderer.close()
    sheet.save(dest/'eye-owner.png')
    (dest/'eye-owner.json').write_text(json.dumps(results,indent=2)+'\n')


if __name__=='__main__':
    main()
