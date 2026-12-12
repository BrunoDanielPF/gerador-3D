"""Joint canvas framing on coherent targets or original drawings, fixed yaw evaluation."""
import argparse,hashlib,json,os,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
os.environ['HF_HUB_OFFLINE']='1'
import numpy as np,trimesh
from PIL import Image,ImageDraw,ImageFont
from scipy.ndimage import binary_erosion
from app.coherent_control import reconstruct_control,fit_cardinal_frame,CARDINALS
from app.joint_canvas import joint_frames
from app.master_benchmark import outward_copy,compare_geometry
from app.stage_quality import silhouette_metrics
from app.texturing import SurfaceRenderer
from app.generation_lock import run_exclusive
from scripts.benchmark_stage_quality import CASES,ROLES,board,rgba_image
from scripts.experiment_projective_bands import sha,save

BASE_COMMIT='c2064f520409588ee6894a3a25f7364241065086'
RESERVED=('front_left','back_left','back_right','front_right')


def verify_baseline_source(parent):
    result={}
    for path,digest in parent['code_sha256'].items():
        blob=subprocess.run(['git','show',f'{BASE_COMMIT}:{path}'],cwd=ROOT,capture_output=True,check=True).stdout
        lf=blob.replace(b'\r\n',b'\n')
        if digest not in {hashlib.sha256(lf).hexdigest(),hashlib.sha256(lf.replace(b'\n',b'\r\n')).hexdigest()}:
            raise ValueError('Frozen baseline code not found in recorded commit: '+path)
        result[path]=dict(manifest_sha256=digest,git_commit=BASE_COMMIT,newline_normalization_only=True)
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--domain',choices=['coherent','original'],required=True);parser.add_argument('--controls',type=Path,default=ROOT/'data/experiments/coherent-controls-v1');parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=False)
    parent=json.loads((args.controls/'manifest.json').read_text(encoding='utf-8'))
    if parent['status']!='completed' or not parent['source_unchanged']:raise ValueError('Completed coherent controls required.')
    baseline_source=verify_baseline_source(parent)
    controls=json.loads((args.controls/'summary.json').read_text(encoding='utf-8'))
    manifest=dict(status='running',domain=args.domain,input_sha256={},code_sha256={p:sha(ROOT/p) for p in ('app/joint_canvas.py','app/coherent_control.py','app/master_benchmark.py','scripts/experiment_joint_canvas.py')},
        baseline_source=baseline_source,baseline_generation_reused=args.domain=='coherent',baseline_commit=BASE_COMMIT,
        conditioning_roles=list(CARDINALS),placement_roles=list(CARDINALS),reserved_roles=list(RESERVED),fixed_yaw=0,
        border=.15,resolution=256,steps=8,seed=12345,known_development_cases=True,applied_to_production=False,
        criteria=dict(per_case_minimum_relative_gain=.05,per_case_minimum_absolute_gain_pixels=.2,maximum_iou_loss=.005,maximum_contour_regression=.05,
            global_minimum_improved_cases=3,global_minimum_relative_gain=.1),
        limitations=['One seed; no confirmed anatomical detector or self-intersection certification.',
            'Original prepared PNGs may already have independent framing; this cannot recover lost original scale.',
            'Coherent native meshes reused by exact SHA and frozen source commit. Original domain performs both inferences anew.'])
    save(args.output/'manifest.json',manifest);summary={}
    for case,ident in CASES.items():
        out=args.output/case;out.mkdir();folder=ROOT/'data/models'/ident
        if args.domain=='coherent':
            record=controls[case];refs_dir=args.controls/case/'references'
            target_path=args.controls/case/'source.glb'
            if sha(target_path)!=record['source_asset_sha256']:raise ValueError('Known source drift.')
            camera_records={r:c['camera'] for r,c in record['cameras'].items()};matrices={r:np.asarray(c['matrix']) for r,c in record['cameras'].items()}
            for role,digest in record['reference_sha256'].items():
                if sha(refs_dir/f'{role}.png')!=digest:raise ValueError('Known reference drift.')
        else:
            frozen_path=ROOT/'data/experiments/stage-quality-v4'/case/'report.json'
            frozen=json.loads(frozen_path.read_text(encoding='utf-8'))
            for path,digest in frozen['input_sha256'].items():
                if sha(ROOT/path)!=digest:raise ValueError('Original control drift.')
            manifest['input_sha256'].update(frozen['input_sha256']);manifest['input_sha256'][str(frozen_path)]=sha(frozen_path)
            refs_dir=folder/'references';target_path=folder/'model-high.glb'
            camera_records=frozen['baseline_camera_records'];matrices={r:np.asarray(m) for r,m in frozen['fixed_matrices'].items()}
        refs={r:Image.open(refs_dir/f'{r}.png').convert('RGBA') for r in ROLES}
        target=trimesh.load(target_path,force='mesh',process=False);cameras={r:(camera_records[r],matrices[r]) for r in ROLES}
        for path in [target_path,*[refs_dir/f'{r}.png' for r in ROLES]]:manifest['input_sha256'][str(path)]=sha(path)
        framed,transform=joint_frames({r:refs[r] for r in CARDINALS});prepared=out/'conditioning';prepared.mkdir()
        for role,image in framed.items():image.save(prepared/f'{role}.png')
        report=dict(source=ident,domain=args.domain,transform=transform,variants={},applied_to_final_model=False)
        images={};masks={}
        if args.domain=='original':
            for role in ROLES:
                path=ROOT/'data/experiments/head-bundles-v1'/case/'masks'/f'{role}.png'
                if path.exists():masks[role]=np.asarray(Image.open(path).convert('L'));manifest['input_sha256'][str(path)]=sha(path)
        for key in ('native','joint_canvas'):
            if key=='native' and args.domain=='coherent':
                path=args.controls/case/'native-native.glb'
                if sha(path)!=controls[case]['variants']['native']['native_sha256']:raise ValueError('Cached neural geometry drift.')
                mesh=trimesh.load(path,force='mesh',process=False);stats=controls[case]['variants']['native']['stats']
                cached_placement=controls[case]['variants']['native']['placement'];new_inference=False
                manifest['input_sha256'][str(path)]=sha(path)
            else:
                print(args.domain,case,key,'INFERENCE',flush=True)
                mesh,stats=reconstruct_control({r:refs[r] for r in CARDINALS},key,notify=lambda msg:print(args.domain,case,key,msg,flush=True));cached_placement=None;new_inference=True
            raw_path=out/f'{key}-native.glb';mesh.export(raw_path);mesh,winding=outward_copy(mesh)
            if cached_placement is None:_,placement=fit_cardinal_frame(mesh,target,cameras,refs)
            else:placement=cached_placement
            matrix=next(c['matrix'] for c in placement['candidates'] if c['yaw']==0);mesh.apply_transform(matrix);mesh.export(out/f'{key}-aligned.glb')
            renderer=SurfaceRenderer(mesh,clay=True);metrics={};images[key]={}
            try:
                for role in ROLES:
                    rgba=renderer.render(matrices[role],512);entry=silhouette_metrics(np.asarray(refs[role])[:,:,3]>128,rgba[:,:,3]>.5)
                    if role in masks and (masks[role]>128).any():
                        yy,xx=np.nonzero(masks[role]>128);x0,x1=max(0,xx.min()-10),min(512,xx.max()+11);y0,y1=max(0,yy.min()-10),min(512,yy.max()+11)
                        entry['head_window']=silhouette_metrics(np.asarray(refs[role])[y0:y1,x0:x1,3]>128,rgba[y0:y1,x0:x1,3]>.5)
                    metrics[role]=entry;images[key][role]=rgba_image(rgba)
            finally:renderer.close()
            report['variants'][key]=dict(metrics=metrics,stats=stats,new_inference_executed=new_inference,winding=winding,placement=placement,native_sha256=sha(raw_path))
            save(out/'report.json',report)
        a=report['variants']['native']['metrics'];b=report['variants']['joint_canvas']['metrics'];decision=compare_geometry(a,b,RESERVED)
        all_stable=all(b[r]['valid'] and b[r]['iou']>=a[r]['iou']-.005 and b[r]['contour_pixels']<=a[r]['contour_pixels']*1.05 for r in ROLES)
        head_roles=[r for r in ROLES if 'head_window' in a[r]]
        head_stable=all(b[r]['head_window']['valid'] and b[r]['head_window']['iou']>=a[r]['head_window']['iou']-.005 and b[r]['head_window']['contour_pixels']<=a[r]['head_window']['contour_pixels']*1.05 for r in head_roles)
        decision.update(all_eight_views_stable=all_stable,head_window_views=len(head_roles),head_window_stable=head_stable,
            accepted=bool(decision['accepted'] and all_stable and head_stable),global_promotion=False)
        report.update(decision=decision,source_unchanged=all(sha(ROOT/p)==d for p,d in manifest['input_sha256'].items()))
        summary[case]=report;save(out/'report.json',report);save(args.output/'summary.json',summary)
        board(out/'comparison.jpg',[('reference','Referencia'),('native','Recorte independente'),('joint_canvas','Transformacao conjunta')],('front','front_left','back_right'),images,refs)
        print(args.domain,case,'RESULT',decision,flush=True)
    manifest.update(status='completed',source_unchanged=all(sha(ROOT/p)==d for p,d in manifest['input_sha256'].items()),
        global_numeric_candidate=sum(r['decision']['accepted'] and r['decision']['after']['mean_contour_pixels']<=r['decision']['before']['mean_contour_pixels']*.9 for r in summary.values())>=3)
    save(args.output/'manifest.json',manifest)


if __name__=='__main__':run_exclusive(main)
