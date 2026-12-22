"""Compare post-export LODs against input drawings, independently of atlas fidelity."""
from compare_painted_levels import ROOT, OUT, WORK, DEST, CASES, ROLES, Image, np, json, save, sha, trimesh, known_cameras, SurfaceRenderer, binary_erosion
from scipy.ndimage import sobel


def main():
    metrics=json.loads((DEST/'metrics.json').read_text())
    result={}
    for case,ident in list(CASES.items())+[('lantern',None)]:
        if ident:
            folder=ROOT/'data/models'/ident/'references'
            stage=json.loads((ROOT/'data/experiments/stage-quality-v4'/case/'report.json').read_text())
            assert all(sha(ROOT/p)==d for p,d in stage['input_sha256'].items())
            mats={r:np.array(m) for r,m in stage['fixed_matrices'].items()}
        else:
            folder=OUT
            mesh=trimesh.load(OUT/'source.glb',force='mesh',process=False)
            mats={r:m for r,(_,m) in known_cameras(mesh).items()}
        refs={r:np.asarray(Image.open(folder/f'{r}.png').convert('RGBA'))/255 for r in ROLES}
        result[case]={}
        for level,record in metrics[case]['levels'].items():
            filename='model.glb' if level=='0' else f'model-lod{level}.glb'
            frames=[]
            for key in ('current','preserve'):
                path=WORK/case/key/filename
                assert sha(path)==record['assets'][key]['sha256']
                rr=SurfaceRenderer(trimesh.load(path,force='mesh',process=False))
                try:
                    frames.append({r:rr.render(mats[r],512) for r in ROLES})
                finally:
                    rr.close()
            row=result[case][level]={}
            for r in ROLES:
                target=refs[r]
                mask=binary_erosion((target[:,:,3]>.5)&(frames[0][r][:,:,3]>.5)&(frames[1][r][:,:,3]>.5),iterations=2)
                assert mask.sum()>40
                def edges(im):
                    gray=im[:,:,:3].mean(2)
                    return np.hypot(sobel(gray,0),sobel(gray,1))/8
                edge=edges(target)
                row[r]=dict(pixels=int(mask.sum()),
                    rgb=[float(np.abs(f[r][mask,:3]-target[mask,:3]).mean()) for f in frames],
                    gradient=[float(np.abs(edges(f[r])-edge)[mask].mean()) for f in frames])
        for metric in ('rgb','gradient'):
            a,b=np.array([x[metric] for row in result[case].values() for r,x in row.items() if '_' in r]).T
            print(case,metric,round(100*(1-b.mean()/a.mean()),3),int((b<a).sum()),round(100*(b/a-1).max(),3))
    save(DEST/'references.json',result)


if __name__=='__main__':
    main()
