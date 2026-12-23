"""Paired high-density paint experiment on fixed reduced surfaces."""
from compare_painted_levels import (ROOT, OUT, WORK, CASES, ROLES, CARDINALS, np, trimesh, sha,
    known_cameras, passes, rgba_image, ReferenceSetSampler, MasterAtlasSampler, baked, binary_erosion)
from scipy.ndimage import sobel
import json

RUN=ROOT/'data/experiments/paint-detail-v1'


def errors(target,image,valid):
    def grad(x):
        lum=x[:,:,:3].mean(axis=2)
        return np.stack([sobel(lum,axis=i)/8 for i in (0,1)],axis=-1)
    return [float(np.abs(target[valid,:3]-image[valid,:3]).mean()),float(np.abs(grad(target)[valid]-grad(image)[valid]).mean())]


def evaluate(case,ident):
    source=ROOT/'data/experiments/master-atlas-v1'/case/'master/model.glb' if ident else OUT/'master/model.glb'
    master=trimesh.load(source,force='mesh',process=False)
    cams=known_cameras(master)
    ref=passes(master,cams)
    views={r:(rgba_image(ref[r][0]),*cams[r]) for r in CARDINALS}
    for level in (2,1):
        dest=RUN/case/str(level)
        dest.mkdir(parents=True,exist_ok=True)
        path=WORK/case/'preserve'/f'model-lod{level}.glb'
        old=trimesh.load(path,force='mesh',process=False)
        geo=trimesh.Trimesh(old.vertices,old.faces,process=False)
        geo.merge_vertices()
        np.testing.assert_array_equal(geo.triangles,old.triangles)
        candidate=dest/'model.glb'
        if not candidate.exists():
            sampler=MasterAtlasSampler(master,ReferenceSetSampler(geo,views),master.extents.max()*.02)
            baked(geo,sampler,views,'model.glb',dest).export(candidate)
        new=trimesh.load(candidate,force='mesh',process=False)
        np.testing.assert_array_equal(new.triangles,old.triangles)
        a,b=passes(old,cams),passes(new,cams)
        scores={}
        for r in ROLES:
            t,x,y=ref[r][0],a[r][0],b[r][0]
            mask=binary_erosion((t[:,:,3]>.5)&(x[:,:,3]>.5)&(y[:,:,3]>.5),iterations=2)
            scores[r]=[errors(t,img,mask) for img in (x,y)]
            if r in ('front','front_left','left','front_right'):
                for name,img in [('master',t),('old',x),('new',y)]:
                    rgba_image(img).save(dest/f'{r}-{name}.png')
        record=dict(source=sha(source),baseline=sha(path),candidate=sha(candidate),bytes=[path.stat().st_size,candidate.stat().st_size],scores=scores)
        (dest/'report.json').write_text(json.dumps(record,indent=2))
        print(case,level,np.mean(list(scores.values()),axis=0),flush=True)


if __name__=='__main__':
    for name,ident in [*CASES.items(),('lantern',None)]:
        evaluate(name,ident)
