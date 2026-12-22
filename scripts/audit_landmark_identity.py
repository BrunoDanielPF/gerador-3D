"""Check bilateral labels and visibility without changing assisted observations."""
from audit_eye_deform import ROOT, CASES, Image, ImageDraw, np, json, sha, load_paint_mesh, SurfaceRenderer
from app.eye_visibility import shared_rays,camera,gap,pixel

ROLES=('left','front_left','front','front_right','right')


def check_order(points,reference,uncertainty=2):
    flags=[]
    for first in points:
        if not first.endswith('_minus_x'):
            continue
        second=first.replace('_minus_x','_plus_x')
        if second not in points or not {first,second}.issubset(reference):
            continue
        gap_a=reference[second][0]-reference[first][0]
        gap_b=points[second][0]-points[first][0]
        if min(abs(gap_a),abs(gap_b))<=2*uncertainty:
            flags.append((first,second,'ambiguous'))
        elif gap_a*gap_b<0:
            flags.append((first,second,'inverted'))
    return flags


def review(cases,tolerance):
    from collections import Counter
    reasons=Counter()
    for item in cases.values():
        for track in item.get('tracks',{}).values():
            for obs in track['diagonals'].values():
                reason=obs['status']
                if reason=='measurable':
                    if track['hit']['worst_px']>tolerance:
                        reason='inconsistent_fit'
                    elif obs['error']>tolerance:
                        reason='inconsistent_diagonal'
                    else:
                        reason='within_tolerance'
                obs['review']=reason
                reasons[reason]+=1
    return dict(tolerance=tolerance,counts=dict(reasons))


def main():
    dest=ROOT/'docs/images/identity-review'
    dest.mkdir(exist_ok=True)
    file=ROOT/'docs/annotations/head-landmarks-v1.json'
    data=json.loads(file.read_text())
    result=dict(annotations=sha(file),cases={})
    sheet=Image.new('RGB',(1200,610),'#202331')
    labels=ImageDraw.Draw(sheet)
    for i,title in enumerate(('Perfil esq.','3/4 esq.','Frente','3/4 dir.','Perfil dir.')):
        labels.text((i*240+82,12),title)
    labels.text((18,580),'Ciano = lado esquerdo na frente     Rosa = lado direito na frente     Verde = ponta do nariz     Borda amarela = ordem invertida')
    for j,(case,ident) in enumerate(CASES.items()):
        spec=data['cases'][case]
        if not spec['views']:
            result['cases'][case]=dict(status='no facial annotations')
            continue
        dest_case=result['cases'][case]=dict(flags={},tracks={})
        stage=json.loads((ROOT/'data/experiments/stage-quality-v4'/case/'report.json').read_text())
        assert all(sha(ROOT/p)==h for p,h in stage['input_sha256'].items())
        folder=ROOT/'data/models'/ident
        assert spec['source']==ident
        points={r:v['points'] for r,v in spec['views'].items()}
        mats={k:np.asarray(m) for k,m in stage['fixed_matrices'].items()}
        for i,r in enumerate(ROLES):
            path=folder/'references'/(r+'.png')
            assert sha(path)==spec['views'][r]['reference_sha256']
            marks=points[r]
            flags=check_order(marks,points['front'],data['uncertainty_pixels'])
            dest_case['flags'][r]=flags
            x,y=np.rint(np.mean(list(marks.values()),axis=0)).astype(int)-[60,45]
            im=Image.open(path).convert('RGBA').crop((x,y,x+120,y+90)).resize((240,180))
            draw=ImageDraw.Draw(im)
            if flags:
                draw.rectangle((0,0,239,179),outline='#ffce32',width=4)
            for name,(u,v) in marks.items():
                u,v=(u-x)*2,(v-y)*2
                draw.ellipse((u-6,v-6,u+6,v+6),outline='#00f3ff' if 'minus' in name else '#ee11d0' if 'plus' in name else '#00ff00',width=2)
            sheet.paste(im,(240*i,32+180*j),im)
        mesh=load_paint_mesh(folder/'model.glb')
        extent=mesh.extents.max()
        rr=SurfaceRenderer(mesh)
        try:
            front=rr.render(mats['front'],512,positions=True)
        finally:
            rr.close()
        for name,xy in points['front'].items():
            roles=['front']+[r for r in ('left','right') if name in points[r]]
            hit=shared_rays(front,[mats[r] for r in roles],[points[r][name] for r in roles],mesh.triangles,extent)
            u,v=hit['front']
            p=front[v,u,:3].astype(float)
            row=dest_case['tracks'][name]=dict(fit=roles,hit=hit,diagonals={})
            for r in ('front_left','front_right'):
                m=mats[r]
                projected=pixel(m,p)
                visible=bool(gap(mesh.triangles,camera(m),p)<extent*1e-4 and np.all((projected>=0)&(projected<512)))
                flagged=any(name in pair[:2] for pair in dest_case['flags'][r])
                obs=points[r].get(name)
                status='unannotated' if obs is None else 'identity_conflict' if flagged else 'occluded' if not visible else 'measurable'
                row['diagonals'][r]=dict(status=status,visible=visible,pixel=projected.tolist(),annotation=obs,
                    error=float(np.linalg.norm(projected-obs)) if status=='measurable' else None)
            print(case,name,hit['skipped'],[x['status'] for x in row['diagonals'].values()],flush=True)
    result['review']=review(result['cases'],data['uncertainty_pixels'])
    sheet.save(dest/'annotations.png')
    (dest/'report.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':
    main()
