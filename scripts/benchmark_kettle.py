"""Independent kettle trial for the constrained reducer. No tuning on the holdout."""
import benchmark_lantern as trial
from benchmark_lantern import (ROOT, ROLES, CARDINALS, RESERVED, np, trimesh, sha, save, json, Image,
    baked, known_cameras, ReferenceSetSampler, MasterAtlasSampler, verify_paths, rgba_image, board,
    run_exclusive, topology, measure)
from compare_painted_levels import passes, score, reduce_closed
from summarize_painted_levels import summarize
import sys

WORK=ROOT/'data/experiments/kettle-v1'
DEST=ROOT/'docs/images/kettle'


def fixture():
    pieces=[]
    teal=(34,144,134)
    gold=(255,176,46)
    dark=(42,51,67)
    def add(m,color):
        m.visual.vertex_colors=(*color,255)
        pieces.append(m)
    def profile(points,c):
        m=trimesh.creation.revolve(points,sections=96)
        m.apply_transform(trimesh.transformations.rotation_matrix(-np.pi/2,[1,0,0]))
        add(m,c)
    profile([[0,-.58],[.44,-.58],[.56,-.49],[.63,-.24],[.61,.04],[.51,.24],[.34,.33],[0,.33]],teal)
    profile([[0,.32],[.38,.32],[.38,.36],[.18,.43],[0,.43]],gold)
    profile([[0,.41],[.1,.41],[.115,.53],[0,.53]],dark)
    profile([[0,-.62],[.47,-.62],[.47,-.56],[0,-.56]],dark)
    def rod(a,b,r,s,c):
        d=np.subtract(b,a)
        h=np.linalg.norm(d)
        mesh=trimesh.creation.revolve([[0,0],[r,0],[s,h],[0,h]],sections=48)
        mesh.apply_transform(trimesh.geometry.align_vectors([0,0,1],d/h))
        mesh.apply_translation(a)
        add(mesh,c)
    rod([-.39,-.24,0],[-.94,.23,0],.22,.091,teal)
    rod([-.92,.212,0],[-1.04,.38,0],.092,.135,gold)
    ring=trimesh.creation.torus(major_radius=.405,minor_radius=.052,major_sections=96,minor_sections=20)
    ring.apply_translation([.64,-.08,0])
    add(ring,dark)
    rod([0,-.12,.58],[0,-.12,.64],.145,.145,gold)
    result=trimesh.util.concatenate(pieces)
    result.apply_translation(-result.bounds.mean(0))
    result.apply_scale(2/result.extents.max())
    return result


def freeze():
    WORK.mkdir(parents=True,exist_ok=False)
    DEST.mkdir(parents=True,exist_ok=False)
    fixture().export(WORK/'source.glb')
    files=trial.FILES+['scripts/benchmark_kettle.py','scripts/benchmark_lantern.py',
        'scripts/compare_painted_levels.py','scripts/summarize_painted_levels.py',
        'app/topology_lod.py','app/mesh.py','app/solid_lod.py','app/stage_quality.py']
    protocol=dict(source=sha(WORK/'source.glb'),code={p:sha(ROOT/p) for p in files},
        fixture='Procedural kettle with overlapping pieces, curved spout and ring handle',
        seed=12345,steps=8,resolution=256,conditioning=list(CARDINALS),reserved=RESERVED,
        levels=[24000,12000,6000],tuning=False,
        geometry_gate='Each level: >=10% lower mean surface and contour errors vs current on eight views, closed, same component count and Euler characteristic, within budget, Godot passes. Reserved reference RGB per view may not worsen >2%.',
        paint_gate='Transfer vs per-level direct: >=10% lower mean LOD0 reserved RGB error, no reserved pair >2% worse, visual review required.')
    for d in (WORK,DEST):
        save(d/'protocol.json',protocol)


def compare():
    protocol=trial.check()
    paint=json.loads((WORK/'paint.json').read_text())
    target=trimesh.load(WORK/'source.glb',force='mesh',process=False)
    dense=trimesh.load(WORK/'aligned.glb',force='mesh',process=False)
    master=trimesh.load(WORK/'master/model.glb',force='mesh',process=False)
    cams=known_cameras(target)
    refs={r:Image.open(WORK/(r+'.png')).convert('RGBA') for r in ROLES}
    views={r:(refs[r],*cams[r]) for r in CARDINALS}
    source=passes(master,cams)
    results=dict(levels={},protocol=sha(WORK/'protocol.json'))
    assets=[WORK/'master/model.glb']
    for i,count in enumerate(protocol['levels']):
        name='model.glb' if not i else f'model-lod{i}.glb'
        frames={}
        row=results['levels'][i]=dict(assets={})
        for key in ('current','preserve'):
            if key=='current':
                from app.mesh import simplify_colored
                lod=simplify_colored(dense,count)
            else:
                lod=reduce_closed(dense,count)
            sampler=MasterAtlasSampler(master,ReferenceSetSampler(lod,views),dense.extents.max()*.02)
            out=baked(lod,sampler,views,name,WORK/key)
            path=WORK/key/name
            out.export(path)
            assets.append(path)
            loaded=trimesh.load(path,force='mesh',process=False)
            welded=trimesh.Trimesh(loaded.vertices,loaded.faces,process=False)
            welded.merge_vertices()
            row['assets'][key]=dict(sha256=sha(path),topology=topology(loaded),components=int(welded.body_count),
                euler=int(welded.euler_number),transferred=sampler.last_report['transferred_fraction'])
            frames[key]=passes(loaded,cams)
        row['views']={r:score(source[r],[v[r] for v in frames.values()],dense.extents.max()) for r in ROLES}
        summary=summarize([(dense.body_count,row)])
        row['summary']=summary
        row['refs']={r:measure(refs[r],[v[r][0] for v in frames.values()]) for r in RESERVED}
        a,b=np.array([[v['rgb'] for v in p] for p in row['refs'].values()]).T
        candidate=row['assets']['preserve']
        row['gate']=bool(summary['depth']['gain_percent']>=10 and summary['contour_pixels']['gain_percent']>=10
            and summary['preserve']['closed'] and summary['preserve']['components_preserved']
            and candidate['euler']==dense.euler_number and candidate['topology']['faces']<=count and np.all(b<=a*1.02))
        print(count,summary['depth']['gain_percent'],summary['contour_pixels']['gain_percent'],b/a,row['gate'],flush=True)
        if i==2:
            images={k:{r:rgba_image(v[r][0]) for r in RESERVED} for k,v in dict(master=source,**frames).items()}
            board(DEST/'comparison.jpg',[('reference','Referência'),('master','Mestre'),('current','Atual'),('preserve','Candidato')],RESERVED,images,refs)
        save(DEST/'levels.json',results)
        assets.extend([WORK/'direct'/name,WORK/'transfer'/name])
    verify_paths(assets,WORK/'godot')
    godot=json.loads((WORK/'godot/report.json').read_text())
    godot['input_sha256']={p.relative_to(WORK).as_posix():sha(p) for p in assets}
    save(DEST/'godot.json',godot)
    results['geometry_gate']=all(v['gate'] for v in results['levels'].values()) and godot['passed']
    results['paint_gate']=paint['rgb_gate']
    save(DEST/'levels.json',results)


if __name__=='__main__':
    trial.OUT=WORK
    if sys.argv[1]=='freeze':
        freeze()
    else:
        run_exclusive(dict(infer=trial.infer,evaluate=trial.evaluate,compare=compare)[sys.argv[1]])
