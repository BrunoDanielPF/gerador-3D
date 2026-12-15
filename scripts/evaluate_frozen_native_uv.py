"""Compare frozen-surface UV layouts against the same native appearance field."""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np
from scipy.ndimage import binary_erosion
from app.asset_attributes import load_paint_mesh
from app.sparse_appearance import read_native_post,gltf_to_native
from app.coherent_control import known_cameras
from app.texturing import SurfaceRenderer
from app.stage_quality import appearance_metrics
from scripts.benchmark_stage_quality import ROLES,board,rgba_image
from scripts.experiment_frozen_native_uv import surface_signature
from scripts.experiment_projective_bands import sha,save


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--experiment',type=Path,required=True);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=False)
    manifest=json.loads((args.experiment/'manifest.json').read_text());summary=json.loads((args.experiment/'summary.json').read_text())
    if manifest['status']!='completed':raise ValueError('Completed rebake required.')
    for path,digest in manifest['input_sha256'].items():
        if sha(ROOT/path)!=digest:raise ValueError('Input drift.')
    _,field=read_native_post(args.experiment/'frozen.post');meshes={k:load_paint_mesh(args.experiment/f'{k}.glb') for k in summary};images={k:{} for k in (*meshes,'field')};metrics={};cameras=known_cameras(meshes['box']);positions={}
    for method,mesh in meshes.items():
        if sha(args.experiment/f'{method}.glb')!=summary[method]['sha256'] or surface_signature(mesh)!=manifest['surface_signature']:raise ValueError('Surface or output drift.')
        renderer=SurfaceRenderer(mesh);metrics[method]={}
        try:
            for role in ROLES:
                matrix=cameras[role][1];rgba=renderer.render(matrix,512)
                if method=='box':positions[role]=renderer.render(matrix,512,positions=True)
                position=positions[role];alpha=position[:,:,3]>.5;values,coverage=field.sample(gltf_to_native(position[alpha,:3]),max_nearest_voxels=3.5);direct=np.zeros_like(rgba);colors=np.clip(values[:,:3],0,1);colors[~coverage['valid']]=.5;direct[alpha,:3]=colors;direct[:,:,3]=position[:,:,3]
                valid=np.zeros_like(alpha);valid[alpha]=coverage['interpolated'];valid&=binary_erosion(alpha,iterations=2)
                if not np.array_equal(rgba[:,:,3],direct[:,:,3]):raise ValueError('Frozen geometry produced different alpha.')
                metrics[method][role]=dict(**appearance_metrics(direct,rgba,valid),interpolated_pixels=int(coverage['interpolated'].sum()),nearest_pixels=int(coverage['nearest'].sum()),unknown_pixels=int((~coverage['valid']).sum()))
                images[method][role]=rgba_image(rgba);images['field'][role]=rgba_image(direct)
                images[method][role].save(args.output/f'{role}-{method}.png')
        finally:renderer.close()
    means={k:float(np.mean([v['rgb_mae'] for v in entries.values() if v['valid']])) for k,entries in metrics.items()};board(args.output/'comparison.jpg',[('field','Campo 3D: superficie fixa'),('box','Box UV 1024'),('xatlas','Xatlas 1024')],('front','front_left','back_right'),images,images['field'])
    report=dict(status='completed',metrics=metrics,mean_rgb_vs_field=means,relative_xatlas_gain=1-means['xatlas']/means['box'],surface_exact=True,new_inferences=0,accepted=False,applied_to_production=False,limitation='Representation error only, not source-image fidelity. Same replay sampler, field, triangle surface and atlas size. Interpolation-only metrics exclude bounded nearest fallback. One compatibility case; no generalization claim.',input_sha256={str(args.experiment/p):sha(args.experiment/p) for p in ('manifest.json','summary.json','box.glb','xatlas.glb','frozen.post')},code_sha256={p:sha(ROOT/p) for p in ('scripts/evaluate_frozen_native_uv.py','app/sparse_appearance.py','app/texturing.py')})
    save(args.output/'report.json',report);print(means,flush=True)


if __name__=='__main__':main()
