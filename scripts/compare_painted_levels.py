"""Compare two reducers with identical dense paint sources and paired view masks."""
from benchmark_lantern import (ROOT, OUT, ROLES, CARDINALS, np, trimesh, sha, save, topology,
    baked, known_cameras, ReferenceSetSampler, MasterAtlasSampler, verify_paths, SurfaceRenderer, rgba_image)
from benchmark_stage_quality import CASES
from app.topology_lod import reduce_closed
from app.mesh import simplify_colored
from app.stage_quality import silhouette_metrics
from scipy.ndimage import binary_erosion, distance_transform_edt, maximum_filter, uniform_filter
from PIL import Image,ImageDraw
import json

DEST=ROOT/'docs/images/paired-levels'
WORK=ROOT/'data/experiments/paired-levels-v1'


def passes(mesh,cams):
    rr=SurfaceRenderer(mesh)
    try:
        return {r:(rr.render(m,512),rr.render(m,512,positions=True)) for r,(_,m) in cams.items()}
    finally:
        rr.close()


def score(ref,frames,extent):
    mask=ref[1][:,:,3]>.5
    valid=[p[:,:,3]>.5 for _,p in frames]
    interior=binary_erosion(mask&valid[0]&valid[1],iterations=2)
    if interior.sum()<40:
        raise ValueError('Too little shared surface')
    depth=distance_transform_edt(mask)
    narrow=mask&(depth<=3.5)&(depth==maximum_filter(depth,3))
    rows=[]
    for (color,pos),v in zip(frames,valid):
        delta=np.linalg.norm(pos[interior,:3]-ref[1][interior,:3],axis=1)/extent
        rows.append(dict(silhouette=silhouette_metrics(mask,v),thin_count=int(narrow.sum()),
            missed=int((narrow&~v).sum()),depth=float(delta.mean()),p95=float(np.percentile(delta,95)),
            rgb=float(np.abs(color[interior,:3]-ref[0][interior,:3]).mean())))
    return rows


def crop(sheet,row,name,ref,renders):
    choices=[]
    for r in ROLES:
        diff=np.abs(renders[0][r][0]-renders[1][r][0]).mean(2)
        energy=uniform_filter(diff,64,mode='constant')[32:-32,32:-32]
        y,x=np.unravel_index(energy.argmax(),energy.shape)
        choices.append((float(energy.max()),r,int(x),int(y)))
    _,r,x,y=max(choices)
    top=40+row*198
    ImageDraw.Draw(sheet).text((6,top+80),name+'\n'+r)
    for i,frames in enumerate([ref]+renders):
        tile=rgba_image(frames[r][0]).crop((x,y,x+64,y+64)).resize((192,192),Image.Resampling.NEAREST)
        sheet.paste(tile,(118+i*198,top),tile)
    return [r,x,y]


def main():
    DEST.mkdir(exist_ok=True,parents=True)
    WORK.mkdir(exist_ok=True,parents=True)
    sheet=Image.new('RGB',(720,1030),'#202331')
    for i,label in enumerate(('Mestre','Atual','Topologia preservada')):
        ImageDraw.Draw(sheet).text((145+i*198,14),label)
    results={}
    assets=[]
    for j,(case,ident) in enumerate(list(CASES.items())+[('lantern',None)]):
        src=ROOT/'data/models'/ident/'model-high.glb' if ident else OUT/'aligned.glb'
        atlas=ROOT/'data/experiments/master-atlas-v1'/case/'master/model.glb' if ident else OUT/'master/model.glb'
        dense=trimesh.load(src,force='mesh',process=False)
        master=trimesh.load(atlas,force='mesh',process=False)
        np.testing.assert_allclose(dense.triangles,master.triangles,atol=1e-6)
        cams=known_cameras(dense)
        ref=passes(master,cams)
        views={r:(rgba_image(ref[r][0]),*cams[r]) for r in CARDINALS}
        extent=dense.extents.max()
        record=results[case]=dict(source=sha(src),atlas=sha(atlas),components=int(dense.body_count),levels={})
        for level,count in enumerate((24000,12000,6000)):
            filename='model.glb' if not level else f'model-lod{level}.glb'
            renders=[]
            row=record['levels'][level]=dict(assets={})
            for key,reduce in [('current',simplify_colored),('preserve',reduce_closed)]:
                directory=WORK/case/key
                directory.mkdir(exist_ok=True,parents=True)
                path=directory/filename
                lod=reduce(dense,count)
                sampler=MasterAtlasSampler(master,ReferenceSetSampler(lod,views),extent*.02)
                result=baked(lod,sampler,views,filename,directory)
                result.export(path)
                loaded=trimesh.load(path,force='mesh',process=False)
                welded=trimesh.Trimesh(loaded.vertices,loaded.faces,process=False)
                welded.merge_vertices()
                row['assets'][key]=dict(sha256=sha(path),topology=topology(loaded),components=int(welded.body_count),
                    transferred=sampler.last_report['transferred_fraction'])
                renders.append(passes(loaded,cams))
                assets.append(path)
            row['views']={r:score(ref[r],[v[r] for v in renders],extent) for r in ROLES}
            if level==2:
                record['crop']=crop(sheet,j,('Pescador','Gato','Capivara','Baú','Lanterna')[j],ref,renders)
                sheet.save(DEST/'details.png')
            save(DEST/'metrics.json',results)
            print(case,level,np.mean([[x['rgb'] for x in v] for v in row['views'].values()],axis=0),flush=True)
    verify_paths(assets,WORK/'godot')
    report=json.loads((WORK/'godot/report.json').read_text())
    report['input_sha256']={str(k.relative_to(WORK).as_posix()):sha(k) for k in assets}
    save(DEST/'godot.json',report)


if __name__=='__main__':
    main()
