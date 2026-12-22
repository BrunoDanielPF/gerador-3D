"""Check topology-preserving decimation at fixed budgets on five dense surfaces."""
from benchmark_lantern import ROOT, OUT, np, trimesh, sha, save, topology
from benchmark_stage_quality import CASES
from app.topology_lod import reduce_closed
import time


def main():
    paths={k:ROOT/'data/models'/i/'model-high.glb' for k,i in CASES.items()}
    paths['lantern']=OUT/'aligned.glb'
    results={}
    for case,path in paths.items():
        m=trimesh.load(path,force='mesh',process=False)
        row=results[case]=dict(source=sha(path),levels={})
        for count in (24000,12000,6000):
            start=time.monotonic()
            t=reduce_closed(m,count)
            stats=topology(t)
            stats.update(seconds=round(time.monotonic()-start,2),volume_delta=float(abs(t.volume/m.volume-1)),
                         components=int(t.body_count),original_components=int(m.body_count))
            print(case,count,stats,flush=True)
            row['levels'][count]=stats
        save(ROOT/'docs/images/lantern/preserve.json',results)


if __name__=='__main__':
    main()
