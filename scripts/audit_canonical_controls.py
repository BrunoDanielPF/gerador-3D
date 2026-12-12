"""Audit known-source reconstructions at yaw zero, without new inference."""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np,trimesh
from PIL import Image
from scipy.ndimage import binary_erosion
from app.master_benchmark import outward_copy,metrics_summary,compare_geometry
from app.texturing import SurfaceRenderer
from app.stage_quality import silhouette_metrics
from app.generation_lock import run_exclusive
from scripts.benchmark_stage_quality import ROLES,board,rgba_image
from scripts.experiment_projective_bands import sha,save

RESERVED=('front_left','back_left','back_right','front_right')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ('coherent','reserved','output'):parser.add_argument('--'+key,type=Path,required=True)
    args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=False)
    coherent=json.loads((args.coherent/'manifest.json').read_text(encoding='utf-8'))
    if coherent['status']!='completed':raise ValueError('Completed parent required.')
    cases=json.loads((args.coherent/'summary.json').read_text(encoding='utf-8'))
    robot=json.loads((args.reserved/'report.json').read_text(encoding='utf-8'))
    if robot['status']!='completed':raise ValueError('Completed reserved run required.')
    sources={c:(args.coherent/c,r) for c,r in cases.items()};sources['reserved_robot']=(args.reserved,robot)
    manifest=dict(status='running',input_sha256={},code_sha256={'scripts/audit_canonical_controls.py':sha(Path(__file__))},
        fixed_yaw=0,placement='Reuse yaw-zero similarity transform fitted on cardinal silhouettes only.',
        reserved_roles=list(RESERVED),new_neural_inference=False,applied_to_production=False,
        limitation='Secondary protocol introduced after symmetry failure on known chest. Canonical orientation is an explicit output-coordinate assumption, not semantic proof.')
    save(args.output/'manifest.json',manifest);summary={}
    for case,(folder,report) in sources.items():
        out=args.output/case;out.mkdir();refs={r:Image.open(folder/'references'/f'{r}.png').convert('RGBA') for r in ROLES}
        target=trimesh.load(folder/'source.glb',force='mesh',process=False)
        cameras={r:np.asarray(c['matrix']) for r,c in report['cameras'].items()}
        for path in (folder/'source.glb',folder/'report.json',*[folder/'references'/f'{r}.png' for r in ROLES]):manifest['input_sha256'][str(path)]=sha(path)
        images={};target_positions={};renderer=SurfaceRenderer(target,clay=True)
        try:
            images['source_gray']={}
            for role in ROLES:
                images['source_gray'][role]=rgba_image(renderer.render(cameras[role],512));target_positions[role]=renderer.render(cameras[role],512,positions=True)
        finally:renderer.close()
        result=dict(variants={},original_yaws={k:v['placement']['chosen']['yaw'] for k,v in report['variants'].items()})
        for key,variant in report['variants'].items():
            path=folder/f'{key}-native.glb';manifest['input_sha256'][str(path)]=sha(path)
            mesh=trimesh.load(path,force='mesh',process=False);mesh,_=outward_copy(mesh)
            transform=next(c['matrix'] for c in variant['placement']['candidates'] if c['yaw']==0)
            mesh.apply_transform(transform);mesh.export(out/f'{key}-canonical.glb')
            renderer=SurfaceRenderer(mesh,clay=True);metrics={};images[key]={}
            try:
                for role in ROLES:
                    rgba=renderer.render(cameras[role],512);positions=renderer.render(cameras[role],512,positions=True)
                    entry=silhouette_metrics(np.asarray(refs[role])[:,:,3]>128,rgba[:,:,3]>.5)
                    overlap=binary_erosion((positions[:,:,3]>.5)&(target_positions[role][:,:,3]>.5),iterations=2)
                    entry['surface_position']=dict(overlap_pixels=int(overlap.sum()),mean_distance_relative=float(np.linalg.norm(positions[overlap,:3]-target_positions[role][overlap,:3],axis=1).mean()/target.extents.max()) if overlap.sum()>=40 else None)
                    metrics[role]=entry;images[key][role]=rgba_image(rgba)
            finally:renderer.close()
            result['variants'][key]=dict(metrics=metrics,reserved=metrics_summary(metrics,RESERVED),stats=variant['stats'])
        result['comparison']=compare_geometry(result['variants']['native']['metrics'],result['variants']['preserve_canvas']['metrics'],RESERVED)
        summary[case]=result;save(out/'report.json',result);save(args.output/'summary.json',summary)
        board(out/'comparison.jpg',[('reference','Origem: cor'),('source_gray','Origem: geometria'),('native','Recorte: yaw fixo'),('preserve_canvas','Tela fixa: yaw fixo')],('front','front_left','back_right'),images,refs)
        print(case,[(k,v['reserved']['mean_contour_pixels']) for k,v in result['variants'].items()],result['comparison']['accepted'],flush=True)
    manifest.update(status='completed',source_unchanged=all(sha(ROOT/p)==d for p,d in manifest['input_sha256'].items()));save(args.output/'manifest.json',manifest)


if __name__=='__main__':run_exclusive(main)
