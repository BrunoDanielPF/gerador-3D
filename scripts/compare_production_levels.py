"""Measure the existing production guard separately from raw simplification."""
from benchmark_lantern import ROOT, OUT, trimesh, sha, save, topology
from benchmark_stage_quality import CASES
from app.mesh import simplify_colored


def main():
    paths={k:ROOT/'data/models'/i/'model-high.glb' for k,i in CASES.items()}
    paths['lantern']=OUT/'aligned.glb'
    results={}
    for case,path in paths.items():
        m=trimesh.load(path,force='mesh',process=False)
        row=results[case]=dict(source=sha(path),levels={})
        for count in (24000,12000,6000):
            try:
                t=simplify_colored(m,count)
                stats=topology(t)
                stats.update(validation=t.metadata['reduction_validation'],volume_delta=float(abs(t.volume/m.volume-1)),
                             components=int(t.body_count),original_components=int(m.body_count))
            except ValueError as error:
                stats=dict(error=str(error))
            print(case,count,stats.get('watertight'),stats.get('error'),flush=True)
            row['levels'][count]=stats
        save(ROOT/'docs/images/lantern/production.json',results)


if __name__=='__main__':
    main()
