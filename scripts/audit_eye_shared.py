"""Search the frozen LOD0 for jointly visible eye centers in two cameras."""
from audit_eye_owner import ROOT, CASES, SurfaceRenderer, load_paint_mesh, np, json, sha


def shared(front, side, matrix, xy, lateral, extent):
    y,x=np.where(front[:,:,3]>.5)
    points=front[y,x,:3]
    clip=points@matrix[:,:3].T+matrix[:,3]
    uv=(clip[:,:2]/clip[:,3:]*[1,-1]+1)*256-.5
    u,v=np.rint(uv).astype(int).T
    valid=(u>=0)&(u<512)&(v>=0)&(v<512)&(clip[:,3]>0)
    hits=side[v.clip(0,511),u.clip(0,511)]
    valid&=(hits[:,3]>.5)&(np.linalg.norm(hits[:,:3]-points,axis=1)<extent*.008)
    if not valid.any():
        return None
    err=np.maximum(np.linalg.norm(np.stack([x,y],axis=1)-xy,axis=1),
                   np.linalg.norm(uv-lateral,axis=1))
    k=np.argmin(np.where(valid,err,np.inf))
    return dict(front=[int(x[k]),int(y[k])],side=uv[k].tolist(),worst_px=float(err[k]),
                within_two=int(np.sum(valid&(err<=2))))


def main():
    annotations=json.loads((ROOT/'docs/annotations/head-landmarks-v1.json').read_text())['cases']
    results={}
    for case,ident in CASES.items():
        stage=json.loads((ROOT/'data/experiments/stage-quality-v4'/case/'report.json').read_text())
        if any(sha(ROOT/p)!=d for p,d in stage['input_sha256'].items()):
            raise ValueError('Source drift')
        views=annotations[case]['views']
        mesh=load_paint_mesh(ROOT/'data/models'/ident/'model.glb')
        matrices={k:np.array(v) for k,v in stage['fixed_matrices'].items()}
        rr=SurfaceRenderer(mesh)
        results[case]={}
        try:
            front=rr.render(matrices['front'],512,positions=True)
            for role in ('left','right'):
                side=rr.render(matrices[role],512,positions=True)
                for name,xy in views.get(role,{}).get('points',{}).items():
                    if name.startswith('eye'):
                        results[case][role]=shared(front,side,matrices[role],
                            views['front']['points'][name],xy,mesh.extents.max())
        finally:
            rr.close()
    (ROOT/'docs/images/eight-input/eye-shared.json').write_text(json.dumps(results,indent=2)+'\n')
    print(results)


if __name__=='__main__':
    main()
