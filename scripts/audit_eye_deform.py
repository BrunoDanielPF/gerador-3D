"""Two-camera eye triangulation and bounded 3D displacement on frozen LOD0."""
from audit_eye_shared import shared, ROOT, CASES, SurfaceRenderer, load_paint_mesh, np, json, sha
from app.stage_quality import silhouette_metrics
from PIL import Image, ImageDraw
from scipy.optimize import least_squares
import trimesh


from app.eye_visibility import camera, gap, pixel, shared_rays


def triangulate(start,cameras,targets):
    def residual(p):
        return np.concatenate([pixel(m,p)-xy for m,xy in zip(cameras,targets)])
    fit=least_squares(residual,start)
    if not fit.success or any((m@np.r_[fit.x,1.])[3]<=0 for m in cameras):
        raise ValueError('Invalid triangulation')
    return fit.x,float(np.linalg.norm(fit.fun.reshape(-1,2),axis=1).max())


def deform(vertices,pairs,sigma):
    # Bound the sum of maximum Gaussian gradients below one.
    delta=np.zeros_like(vertices,dtype=float)
    bound=0.
    for start,end in pairs:
        d=end-start
        bound+=np.linalg.norm(d)*np.exp(-.5)/sigma
        weight=np.exp(-.5*np.square((vertices-start)/sigma).sum(axis=1))
        delta+=weight[:,None]*d
    return vertices+delta/max(1.,bound/.8)


def render(mesh,matrices):
    rr=SurfaceRenderer(mesh,clay=True)
    try:
        return {r:(rr.render(m,512,positions=True),rr.render(m,512)) for r,m in matrices.items()}
    finally:
        rr.close()


def protect(vertices, moved, frames, mats):
    from scipy.ndimage import distance_transform_edt
    weight=np.ones(len(vertices))
    for role in ('front','left','right','back'):
        pos=frames[role][0]
        distance=distance_transform_edt(pos[:,:,3]>.5)
        clip=vertices@mats[role][:,:3].T+mats[role][:,3]
        uv=(clip[:,:2]/clip[:,3:]*[1,-1]+1)*256-.5
        u,v=np.rint(uv).astype(int).clip(0,511).T
        t=np.clip((distance[v,u]-3)/25,0.,1.)
        weight=np.minimum(weight,t*t*(3-2*t))
    return vertices+(moved-vertices)*weight[:,None]


def main():
    import sys
    guarded='--protect' in sys.argv
    prefix='eye-protected' if guarded else 'eye-deform'
    exact='--rays' in sys.argv
    if exact:
        prefix+='-rays'
    dest=ROOT/'docs/images/eight-input'
    annotations=json.loads((ROOT/'docs/annotations/head-landmarks-v1.json').read_text())['cases']
    results={}
    sheet=Image.new('RGB',(720,32+8*160),'#202331')
    draw=ImageDraw.Draw(sheet)
    for k,title in enumerate(('Referência','Malha atual','Deformação')):
        draw.text((132+k*200,8),title)
    for j,(case,ident) in enumerate(CASES.items()):
        stage=json.loads((ROOT/'data/experiments/stage-quality-v4'/case/'report.json').read_text())
        if any(sha(ROOT/p)!=d for p,d in stage['input_sha256'].items()):
            raise ValueError('Source drift')
        folder=ROOT/'data/models'/ident
        views=annotations[case]['views']
        src=load_paint_mesh(folder/'model.glb')
        mesh=trimesh.Trimesh(vertices=src.vertices,faces=src.faces,process=False)
        extent=mesh.extents.max()
        mats={k:np.array(v) for k,v in stage['fixed_matrices'].items()}
        base=render(mesh,mats)
        def select(frames,geometry,role,frontal,xy):
            if exact:
                return shared_rays(frames['front'][0],(mats['front'],mats[role]),
                                   (frontal,xy),geometry.triangles,extent)
            return shared(frames['front'][0],frames[role][0],mats[role],frontal,xy,extent)
        pairs=[]
        tracks={}
        report=results[case]=dict(eyes={},contours={})
        for role in ('left','right'):
            for name,xy in views.get(role,{}).get('points',{}).items():
                if not name.startswith('eye'):
                    continue
                frontal=views['front']['points'][name]
                initial=select(base,mesh,role,frontal,xy)
                x,y=initial['front']
                start=base['front'][0][y,x,:3].astype(float)
                end,err=triangulate(start,[mats['front'],mats[role]],[frontal,xy])
                if initial['worst_px']>err+2:
                    pairs.append((start,end))
                tracks[name]=(role,frontal,xy)
                report['eyes'][name]=dict(before=initial['worst_px'],free=err,
                    distance=float(np.linalg.norm(start-end)/extent),validation={})
        moved=deform(mesh.vertices,pairs,.075*extent)
        if guarded:
            moved=protect(mesh.vertices,moved,base,mats)
            for step in range(10):
                trial=trimesh.Trimesh(vertices=moved,faces=mesh.faces,process=False)
                if np.all((mesh.face_normals*trial.face_normals).sum(1)>0):
                    break
                moved=(moved+mesh.vertices)/2
            else:
                moved=mesh.vertices
        changed=trimesh.Trimesh(vertices=moved,faces=mesh.faces,process=False)
        report['inversions']=int(((mesh.face_normals*changed.face_normals).sum(1)<0).sum())
        report['max_shift']=float(np.linalg.norm(mesh.vertices-changed.vertices,axis=1).max()/extent)
        test=render(changed,mats)
        for name,(role,frontal,xy) in tracks.items():
            eye=report['eyes'][name]
            for t,frames in enumerate((base,test)):
                result=select(test,changed,role,frontal,xy) if t else select(base,mesh,role,frontal,xy)
                if exact:
                    eye.setdefault('selection',[]).append(result)
                if t:
                    eye['after']=result['worst_px']
                x,y=result['front']
                point=frames['front'][0][y,x,:3]
                for r in ('front_left','front_right'):
                    target=views[r]['points'].get(name)
                    if target is None:
                        continue
                    uv=pixel(mats[r],point)
                    visible=gap((mesh,changed)[t].triangles,camera(mats[r]),point)<extent*1e-4
                    eye['validation'].setdefault(r,[]).append(float(np.linalg.norm(uv-target)) if visible else None)
        for r in mats:
            ref=Image.open(folder/'references'/f'{r}.png').convert('RGBA')
            report['contours'][r]=[silhouette_metrics(np.asarray(ref)[:,:,3]>127,
                f[r][0][:,:,3]>.5)['contour_pixels'] for f in (base,test)]
            if r in ('front_left','front_right'):
                row=32+(2*j+int(r=='front_right'))*160
                draw.text((5,row+60),('Pescador','Gato','Capivara','Baú')[j]+'\n'+r)
                pts=list(views.get(r,{}).get('points',{}).values())
                x,y=np.mean(pts,axis=0).astype(int) if pts else (256,256)
                for k,img in enumerate((ref,base[r][1],test[r][1])):
                    if k:
                        img=Image.fromarray(np.clip(img*255,0,255).astype('uint8'))
                    tile=img.crop((x-100,y-80,x+100,y+80))
                    sheet.paste(tile,(105+k*200,row),tile)
        print(case,report['inversions'],report['eyes'])
    sheet.save(dest/(prefix+'.png'))
    (dest/(prefix+'.json')).write_text(json.dumps(results,indent=2)+'\n')


if __name__=='__main__':
    main()
