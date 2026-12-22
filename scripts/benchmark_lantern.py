"""Frozen independent procedural lantern, native reconstruction and transfer."""
from benchmark_reserved_robot import (ROOT, ROLES, CARDINALS, np, trimesh, json, Image,
    known_cameras, reconstruct_control, outward_copy, fit_cardinal_frame, SurfaceRenderer,
    silhouette_metrics, run_exclusive, board, rgba_image, sha, save)
from audit_master_seams import measure, render, rasterize_uv, distance_transform_edt
from audit_known_paint import project
from app.geodesic_paint import complete
from app.master_atlas import MasterAtlasSampler
from app.reference_views import ReferenceSetSampler
from app.texturing import TextureBaker
from verify_study_godot import verify_paths
import sys

OUT=ROOT/'data/experiments/lantern-v1'
RESERVED=[r for r in ROLES if r not in CARDINALS]
FILES=['scripts/'+s+'.py' for s in ('benchmark_lantern','audit_master_seams','audit_known_paint',
       'audit_atlas_centers','verify_study_godot')]+['app/'+s+'.py' for s in ('coherent_control',
       'master_benchmark','reference_views','texturing','master_atlas','geodesic_paint','godot_delivery')]


def freeze():
    OUT.mkdir(parents=True,exist_ok=False)
    parts=[]
    navy=(25,55,79)
    gold=(233,133,35)
    def rod(p,q,r,c,r2=None):
        height=np.linalg.norm(np.subtract(p,q))
        shape=trimesh.creation.revolve([[0,0],[r,0],[r2 or r,height],[0,height]],sections=32)
        shape.apply_transform(trimesh.geometry.align_vectors([0,0,1],np.subtract(q,p)/height))
        shape.apply_translation(p)
        shape.visual.vertex_colors=(*c,255)
        parts.append(shape)
    rod([0,-.9,0],[0,-.65,0],.58,navy,.53)
    rod([0,-.65,0],[0,-.57,0],.54,gold)
    rod([0,-.57,0],[0,.36,0],.415,(255,219,124),.36)
    for x in (-.33,.33):
        for z in (-.33,.33):
            rod([x,-.58,z],[x,.39,z],.048,navy)
    rod([0,.36,0],[0,.45,0],.59,navy)
    rod([0,.45,0],[0,.72,0],.57,(40,137,128),.22)
    rod([0,.72,0],[0,.81,0],.22,gold)
    rod([.19,-.76,.44],[.19,-.76,.64],.091,(212,58,40))
    for x in (-.39,.39):
        rod([x,.45,0],[x,1.11,0],.037,navy)
    rod([-.42,1.11,0],[.42,1.11,0],.063,gold)
    target=trimesh.util.concatenate(parts)
    target.apply_translation(-target.bounds.mean(0))
    target.export(OUT/'source.glb')
    save(OUT/'protocol.json',dict(code={p:sha(ROOT/p) for p in FILES},source=sha(OUT/'source.glb'),
        fixture='Procedural lantern with overlapping primitives. No independent artist.',
        conditioning=list(CARDINALS),reserved=RESERVED,seed=12345,steps=8,resolution=256,
        master='native dense, 1024 atlas, pixel centers and geodesic completion',
        baseline='direct four-view projection per LOD',levels=[24000,12000,6000],
        gate='LOD0 reserved mean RGB gain >=10%, no diagonal across LODs >2% worse, topology, Godot and visual review required.',
        tuning=False))


def check():
    p=json.loads((OUT/'protocol.json').read_text())
    assert sha(OUT/'source.glb')==p['source']
    assert all(sha(ROOT/k)==v for k,v in p['code'].items())
    return p


def infer():
    check()
    target=trimesh.load(OUT/'source.glb',force='mesh',process=False)
    cams=known_cameras(target)
    refs={r:rgba_image(a) for r,a in render(target,{r:c[1] for r,c in cams.items()}).items()}
    sheet=Image.new('RGBA',(2048,1024))
    for i,r in enumerate(ROLES):
        refs[r].save(OUT/(r+'.png'))
        sheet.paste(refs[r],(512*(i%4),512*(i//4)))
    sheet.save(OUT/'sheet.png')
    raw,stats=reconstruct_control({r:refs[r] for r in CARDINALS},'native',seed=check()['seed'],notify=lambda m:print(m,flush=True))
    raw.export(OUT/'native.glb')
    oriented,winding=outward_copy(raw)
    master,placement=fit_cardinal_frame(oriented,target,cams,refs)
    master.export(OUT/'aligned.glb')
    save(OUT/'shape.json',dict(stats=stats,placement=placement,winding=winding,
        aligned=sha(OUT/'aligned.glb'),references={r:sha(OUT/(r+'.png')) for r in ROLES}))


def baked(mesh,sampler,views,name,directory):
    directory.mkdir(exist_ok=True)
    ref,cam,matrix=views['front']
    baker=TextureBaker(mesh,ref,sampler,1024,0,calibration=(cam,matrix))
    result=baker(mesh,name,directory)
    np.testing.assert_allclose(result.triangles,mesh.triangles,atol=1e-6)
    return result


def topology(mesh):
    welded=trimesh.Trimesh(mesh.vertices,mesh.faces,process=False)
    welded.merge_vertices()
    counts=np.bincount(welded.edges_unique_inverse)
    return dict(faces=len(mesh.faces),boundary=int((counts==1).sum()),nonmanifold=int((counts>2).sum()),
                watertight=bool(welded.is_watertight),consistent=bool(welded.is_winding_consistent))


def evaluate():
    protocol=check()
    shape=json.loads((OUT/'shape.json').read_text())
    assert shape['aligned']==sha(OUT/'aligned.glb')
    assert all(sha(OUT/(r+'.png'))==shape['references'][r] for r in ROLES)
    source=trimesh.load(OUT/'source.glb',force='mesh',process=False)
    master=trimesh.load(OUT/'aligned.glb',force='mesh',process=False)
    refs={r:Image.open(OUT/(r+'.png')).convert('RGBA') for r in ROLES}
    cams=known_cameras(source)
    mats={r:c[1] for r,c in cams.items()}
    views={r:(refs[r],*cams[r]) for r in CARDINALS}
    sampler=ReferenceSetSampler(master,views)
    painted=baked(master,sampler,views,'model.glb',OUT/'master')
    p,n=rasterize_uv(painted,painted.faces,painted.visual.uv,np.arange(len(painted.vertices)),1024,record_faces=True)
    mask=p[:,:,3]>.5
    normals=n[mask,:3]
    normals/=np.maximum(np.linalg.norm(normals,axis=1,keepdims=True),1e-8)
    rgb,seen=project(sampler,p[mask,:3],normals,True)
    rgb,filled=complete(painted,np.rint(n[mask,3]-1).astype(int),seen,rgb)
    tex=np.zeros(mask.shape+(3,))
    tex[mask]=rgb
    dist,idx=distance_transform_edt(~mask,return_indices=True)
    edge=(~mask)&(dist<=8)
    tex[edge]=tex[idx[0][edge],idx[1][edge]]
    painted.visual.material.baseColorTexture=Image.fromarray(np.uint8(np.clip(tex[::-1],0,1)*255))
    painted.visual.material.baseColorTexture.save(OUT/'master/model-texture.png')
    painted.export(OUT/'master/model.glb')
    report=dict(master=topology(master),filled=int(filled.sum()),levels={},protocol=sha(OUT/'protocol.json'))
    master_frames=render(painted,mats)
    report['shape']={r:silhouette_metrics(np.asarray(refs[r])[:,:,3]>128,master_frames[r][:,:,3]>.5) for r in ROLES}
    report['master_rgb']={r:measure(refs[r],[master_frames[r]])[0] for r in ROLES}
    passed=True
    for level,count in enumerate(protocol['levels']):
        lod=master.simplify_quadric_decimation(face_count=count)
        filename='model.glb' if not level else f'model-lod{level}.glb'
        direct=ReferenceSetSampler(lod,views)
        transfer=MasterAtlasSampler(painted,direct,master.extents.max()*.02)
        frames={}
        for key,method in [('direct',direct),('transfer',transfer)]:
            obj=baked(lod,method,views,filename,OUT/key)
            path=OUT/key/filename
            obj.export(path)
            frames[key]=render(trimesh.load(path,force='mesh',process=False),mats)
        scores={r:measure(refs[r],[v[r] for v in frames.values()]) for r in ROLES}
        a,b=np.array([[v['rgb'] for v in scores[r]] for r in RESERVED]).T
        gain=float(1-b.mean()/a.mean())
        passed&=bool(np.all(b<=a*1.02) and (level or gain>=.1))
        report['levels'][level]=dict(topology=topology(lod),gain=gain,scores=scores,transfer=transfer.last_report)
        if not level:
            images={k:{r:rgba_image(a) for r,a in v.items()} for k,v in dict(master=master_frames,**frames).items()}
            board(OUT/'comparison.jpg',[('reference','Referência'),('master','Mestre'),('direct','Direta'),('transfer','Transferência')],RESERVED,images,refs)
        print(level,gain,report['levels'][level]['topology'],flush=True)
    report['rgb_gate']=passed
    save(OUT/'paint.json',report)


if __name__=='__main__':
    action=sys.argv[1]
    if action=='freeze':
        freeze()
    elif action=='godot':
        check()
        paths=[OUT/'master/model.glb']+[OUT/k/f for k in ('direct','transfer') for f in ('model.glb','model-lod1.glb','model-lod2.glb')]
        verify_paths(paths,OUT/'godot')
    else:
        run_exclusive({'infer':infer,'evaluate':evaluate}[action])
