"""Paint one frozen dense master and compare transfer against per-LOD projection."""
import argparse,json,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np,trimesh
from PIL import Image
from scipy.ndimage import binary_erosion
from app.asset_attributes import load_paint_mesh
from app.reference_views import ReferenceSetBaker,ReferenceSetSampler
from app.master_atlas import MasterAtlasSampler
from app.texturing import TextureBaker,SurfaceRenderer
from app.generation_lock import run_exclusive
from scripts.benchmark_stage_quality import CASES,ROLES,board,rgba_image
from scripts.experiment_projective_bands import sha,save

CARDINALS=('front','left','back','right')
RESERVED=('front_left','back_left','back_right','front_right')


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=False)
    manifest=dict(status='running',input_sha256={},code_sha256={p:sha(ROOT/p) for p in ('app/master_atlas.py','scripts/experiment_master_atlas.py','app/reference_views.py','app/texturing.py')},
        texel_centers=True,master_texture_resolution=1024,lod_texture_resolutions=[1024,512,256],reference_roles=list(CARDINALS),reserved_roles=list(RESERVED),
        maximum_distance_fraction=.02,normal_cosine=.8,geometry_frozen=True,known_development_cases=True,applied_to_production=False,
        protocol='Basic four-view projection on each LOD versus atlas from one dense master plus bounded surface transfer and same fallback.',
        criterion='At least 10% lower reserved RGB mean on LOD0; no reserved view or lower LOD over 2% worse; final visual/identity review still required.',
        limitation='No semantic component guarantee. Not a direct comparison to every regional refinement of current production paint; RGB error is not semantic sharpness.')
    save(args.output/'manifest.json',manifest);summary={}
    for case,ident in CASES.items():
        out=args.output/case;out.mkdir();folder=ROOT/'data/models'/ident
        source_report=ROOT/'data/experiments/stage-quality-v4'/case/'report.json'
        frozen=json.loads(source_report.read_text(encoding='utf-8'))
        for name,digest in frozen['input_sha256'].items():
            if sha(ROOT/name)!=digest:raise ValueError('Frozen source drift.')
        manifest['input_sha256'].update(frozen['input_sha256']);manifest['input_sha256'][str(source_report)]=sha(source_report)
        cameras={r:dict(frozen['baseline_camera_records'][r],projection_enabled=True) for r in ROLES}
        matrices={r:np.asarray(m) for r,m in frozen['fixed_matrices'].items()}
        refs={r:Image.open(folder/'references'/f'{r}.png').convert('RGBA') for r in ROLES}
        views={r:(refs[r],cameras[r],matrices[r]) for r in CARDINALS}
        master=trimesh.load(folder/'model-high.glb',force='mesh',process=False)
        master_dir=out/'master';master_dir.mkdir();started=time.monotonic()
        print(case,'BAKE MASTER',len(master.faces),flush=True)
        master_baker=ReferenceSetBaker(master,views,1024)
        painted_master=master_baker(master,'model.glb',master_dir);painted_master.export(master_dir/'model.glb')
        report=dict(source=ident,master_triangles=len(master.faces),master_seconds=round(time.monotonic()-started,2),lods={},applied_to_final_model=False)
        for level,filename in enumerate(('model.glb','model-lod1.glb','model-lod2.glb')):
            lod=load_paint_mesh(folder/filename);original_vertices=lod.vertices.copy();renders={};arrays={};stats={}
            for variant in ('per_lod','master_transfer'):
                destination=out/variant;destination.mkdir(exist_ok=True)
                if variant=='per_lod':
                    baker=ReferenceSetBaker(master,views,1024)
                else:
                    fallback=ReferenceSetSampler(lod,views)
                    sampler=MasterAtlasSampler(painted_master,fallback,float(master.extents.max())*.02,.8)
                    baker=TextureBaker(master,refs['front'],sampler,1024,0,calibration=(cameras['front'],matrices['front']))
                painted=baker(lod,filename,destination);painted.export(destination/filename)
                # UV duplication is allowed; original triangle surfaces must remain identical.
                if len(painted.faces)!=len(lod.faces) or not np.allclose(np.sort(painted.triangles,axis=1),np.sort(lod.triangles,axis=1),atol=1e-7):raise ValueError('Paint changed LOD surface.')
                stats[variant]=dict(baker=baker.last_stats,triangles=len(painted.faces))
                if variant=='master_transfer':stats[variant]['transfer']=sampler.last_report
                renderer=SurfaceRenderer(painted);renders[variant]={};arrays[variant]={}
                try:
                    for role in ROLES:
                        rgba=renderer.render(matrices[role],512);renders[variant][role]=rgba_image(rgba);arrays[variant][role]=rgba
                finally:renderer.close()
            metrics={}
            for role in ROLES:
                expected=np.asarray(refs[role],float)/255
                mask=binary_erosion((expected[:,:,3]>.5)&(arrays['per_lod'][role][:,:,3]>.5)&(arrays['master_transfer'][role][:,:,3]>.5),iterations=2)
                metrics[role]=dict(valid=bool(mask.sum()>=40),shared_pixels=int(mask.sum()))
                for variant in arrays:
                    metrics[role][variant]=float(np.abs(arrays[variant][role][mask,:3]-expected[mask,:3]).mean()) if mask.sum()>=40 else None
            report['lods'][str(level)]=dict(metrics=metrics,stats=stats,geometry_preserved=bool(np.array_equal(original_vertices,lod.vertices)))
            if level==0:
                board(out/'comparison.jpg',[('reference','Referencia'),('per_lod','Projecao por LOD'),('master_transfer','Atlas do mestre')],('front','front_left','back_right'),renders,refs)
            save(out/'report.json',report);print(case,'LOD',level,'RGB',[(r,round(metrics[r]['per_lod'],4),round(metrics[r]['master_transfer'],4)) for r in RESERVED],flush=True)
        rows=[v['metrics'][r] for v in report['lods'].values() for r in RESERVED]
        complete=all(v['valid'] for v in rows)
        first=[report['lods']['0']['metrics'][r] for r in RESERVED]
        a=float(np.mean([r['per_lod'] for r in first]));b=float(np.mean([r['master_transfer'] for r in first]))
        stable=complete and all(v['master_transfer']<=v['per_lod']*1.02 for v in rows)
        report['decision']=dict(lod0_reserved_before=a,lod0_reserved_after=b,relative_gain=1-b/a,
            all_reserved_lods_stable=stable,numeric_screen_passed=bool(complete and stable and b<=a*.9),global_promotion=False)
        report['source_unchanged']=all(sha(ROOT/p)==d for p,d in frozen['input_sha256'].items())
        summary[case]=report;save(out/'report.json',report);save(args.output/'summary.json',summary)
    manifest.update(status='completed',source_unchanged=all(sha(ROOT/p)==d for p,d in manifest['input_sha256'].items()));save(args.output/'manifest.json',manifest)


if __name__=='__main__':run_exclusive(main)
