"""Exploratory topology retry on dense controls, separate from the blind trial."""
from benchmark_lantern import (ROOT, OUT, np, trimesh, sha, save, topology, verify_paths,
    baked, known_cameras, CARDINALS, Image, ReferenceSetSampler, MasterAtlasSampler)
from benchmark_stage_quality import CASES


def main():
    out=OUT/'retry'
    out.mkdir(exist_ok=False)
    report={}
    paths={k:ROOT/'data/models'/i/'model-high.glb' for k,i in CASES.items()}
    paths['lantern']=OUT/'aligned.glb'
    for case,path in paths.items():
        m=trimesh.load(path,force='mesh',process=False)
        record=report[case]=dict(source=sha(path),original=topology(m),levels={})
        for count in (24000,12000,6000):
            row=record['levels'][count]={}
            for ag in (7,5):
                t=m.simplify_quadric_decimation(face_count=count,aggression=ag)
                t.vertices=np.asarray(t.vertices,dtype=np.float32)
                row[ag]=topology(t)
            print(case,count,[v['nonmanifold'] for v in row.values()],flush=True)
    # Re-export only the exploratory lantern retry, without rerunning inference.
    m=trimesh.load(paths['lantern'],force='mesh',process=False)
    t=m.simplify_quadric_decimation(face_count=6000,aggression=5)
    t.vertices=np.asarray(t.vertices,dtype=np.float32)
    source=trimesh.load(OUT/'source.glb',force='mesh',process=False)
    cameras=known_cameras(source)
    views={r:(Image.open(OUT/(r+'.png')).convert('RGBA'),*cameras[r]) for r in CARDINALS}
    painted=trimesh.load(OUT/'master/model.glb',force='mesh',process=False)
    transfer=MasterAtlasSampler(painted,ReferenceSetSampler(t,views),m.extents.max()*.02)
    result=baked(t,transfer,views,'model-lod2.glb',out)
    path=out/'model-lod2.glb'
    result.export(path)
    report['export']=dict(digest=sha(path),topology=topology(trimesh.load(path,force='mesh',process=False)))
    save(ROOT/'docs/images/lantern/retry.json',report)
    verify_paths([path],out/'godot')


if __name__=='__main__':
    main()
