"""Separate native sparse-field appearance, postprocess geometry and UV sampling."""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np,trimesh
from scipy.ndimage import binary_erosion
from app.sparse_appearance import read_native_post,native_to_gltf,gltf_to_native
from app.asset_attributes import load_paint_mesh
from app.coherent_control import known_cameras
from app.texturing import SurfaceRenderer
from app.stage_quality import appearance_metrics
from scripts.benchmark_stage_quality import ROLES,board,rgba_image
from scripts.experiment_projective_bands import sha,save


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--pilot',type=Path,required=True);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=False)
    pilot=json.loads((args.pilot/'report.json').read_text())
    if pilot['status']!='completed':raise ValueError('Completed native output required.')
    for path,digest in pilot['input_sha256'].items():
        if sha(ROOT/path)!=digest:raise ValueError('Pilot input drift.')
    for name in ('raw.post','model.glb'):
        if sha(args.pilot/name)!=pilot['output_sha256'][name]:raise ValueError('Native output drift.')
    raw,field=read_native_post(args.pilot/'raw.post');mesh=load_paint_mesh(args.pilot/'model.glb');cameras=known_cameras(mesh);images={k:{} for k in ('raw_field','direct_field','uv')};metrics={};positions={};uv={}
    sampled,coverage=field.sample(raw.vertices,max_nearest_voxels=3.5);colors=np.clip(sampled[:,:3],0,1);colors[~coverage['valid']]=.5;raw.vertices=native_to_gltf(raw.vertices);raw.visual=trimesh.visual.ColorVisuals(mesh=raw,vertex_colors=np.c_[np.rint(colors*255).astype('uint8'),np.full(len(colors),255,dtype='uint8')]);raw.export(args.output/'raw-field.glb')
    manifest=dict(status='running',input_sha256={str(args.pilot/p):sha(args.pilot/p) for p in ('report.json','raw.post','model.glb')},code_sha256={p:sha(ROOT/p) for p in ('app/sparse_appearance.py','scripts/audit_native_appearance.py','app/texturing.py')},new_inferences=0,applied_to_production=False,
        limitation='Native generated PBR field versus native UV, not original-image fidelity. Post geometry frozen for per-pixel field/UV comparison. Raw geometry uses per-vertex field colors, a different sampling representation. Fallback is bounded nearest voxel; no source-surface BVH snap or unbounded inpaint. Unknown samples are gray and excluded from interpolation-only metrics.')
    save(args.output/'manifest.json',manifest)
    renderer=SurfaceRenderer(mesh)
    try:
        for role in ROLES:
            matrix=cameras[role][1];uv[role]=renderer.render(matrix,512);positions[role]=renderer.render(matrix,512,positions=True);images['uv'][role]=rgba_image(uv[role])
    finally:renderer.close()
    renderer=SurfaceRenderer(raw)
    try:
        for role in ROLES:images['raw_field'][role]=rgba_image(renderer.render(cameras[role][1],512))
    finally:renderer.close()
    for role in ROLES:
        position=positions[role];alpha=position[:,:,3]>.5;native=gltf_to_native(position[alpha,:3]);sample,available=field.sample(native,max_nearest_voxels=3.5);rendered=np.zeros_like(uv[role]);colors=np.clip(sample[:,:3],0,1);colors[~available['valid']]=.5;rendered[alpha,:3]=colors;rendered[:,:,3]=uv[role][:,:,3];images['direct_field'][role]=rgba_image(rendered)
        valid=np.zeros_like(alpha);valid[alpha]=available['interpolated'];valid&=binary_erosion(alpha,iterations=2)
        entry=dict(**appearance_metrics(rendered,uv[role],valid),surface_pixels=int(alpha.sum()),interpolated_pixels=int(available['interpolated'].sum()),nearest_pixels=int(available['nearest'].sum()),unknown_pixels=int((~available['valid']).sum()),alpha_exact=bool(np.array_equal(rendered[:,:,3],uv[role][:,:,3])))
        yy,xx=np.nonzero(alpha);upper=valid.copy();upper[int(yy.min()+np.ptp(yy)*.35):]=False;entry['upper_window']=appearance_metrics(rendered,uv[role],upper);metrics[role]=entry
        images['direct_field'][role].save(args.output/f'{role}-field.png');images['uv'][role].save(args.output/f'{role}-uv.png')
    columns=[('raw_field','Bruto: campo nos vertices'),('direct_field','Pos-processo: campo 3D'),('uv','Mesma superficie: UV')];board(args.output/'comparison.jpg',columns,('front','front_left','back_right'),images,images['uv'])
    report=dict(metrics=metrics,raw_triangles=len(raw.faces),post_triangles=len(mesh.faces),native_voxels=len(field.coords),resolution=field.resolution,raw_vertex_interpolation_fraction=float(coverage['interpolated'].mean()),raw_vertex_unknown_fraction=float((~coverage['valid']).mean()),same_surface_field_uv=True,mean_uv_vs_field_rgb=float(np.mean([m['rgb_mae'] for m in metrics.values() if m['valid']])),accepted=False)
    save(args.output/'report.json',report);manifest.update(status='completed',source_unchanged=all(sha(ROOT/p)==d for p,d in manifest['input_sha256'].items()));save(args.output/'manifest.json',manifest);print('UV VS FIELD',report['mean_uv_vs_field_rgb'],'RAW/POST',len(raw.faces),len(mesh.faces),flush=True)


if __name__=='__main__':main()
