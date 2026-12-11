"""Real dense UV export on a frozen fisher volume, without neural regeneration."""
import argparse,hashlib,json,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np,trimesh
from PIL import Image
from scipy.spatial import cKDTree
from app.reference_views import ReferenceSetBaker
from app.mesh import export_asset,package_asset
from app.model_job_state import read_verified_export
from app.generation_lock import run_exclusive
from scripts.benchmark_stage_quality import CASES


def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);args=p.parse_args();args.output.mkdir(parents=True,exist_ok=False)
    case='fisher';ident=CASES[case];folder=ROOT/'data/models'/ident;baseline=json.loads((ROOT/'data/experiments/stage-quality-v4'/case/'report.json').read_text(encoding='utf-8'));meta=json.loads((folder/'metadata.json').read_text(encoding='utf-8'))
    for path,digest in baseline['input_sha256'].items():
        if sha(ROOT/path)!=digest:raise ValueError('Frozen source drift.')
    original=trimesh.load(folder/'model-high.glb',force='mesh',process=False);rotation=trimesh.transformations.rotation_matrix(np.pi/2,[1,0,0]);source=original.copy();source.apply_transform(rotation);views={}
    for role in ('front','left','back','right'):
        camera=dict(baseline['baseline_camera_records'][role])
        for key in ('position','target'):camera[key]=trimesh.transform_points([camera[key]],rotation)[0].tolist()
        image=Image.open(folder/'references'/f'{role}.png').convert('RGBA');image.save(args.output/f'reference-{role}.png')
        views[role]=(image,camera,np.asarray(baseline['fixed_matrices'][role])@np.linalg.inv(rotation))
    started=time.monotonic();print('Baking actual dense UV texture:',len(source.faces),'triangles',flush=True)
    baker=ReferenceSetBaker(source,views,1024)
    exported=export_asset(source,args.output,100,meta['size_m'],False,settings=dict(export_mode='faithful',coherent_parts=False),appearance=baker,notify=lambda p,s:print(p,s,flush=True))
    verified=read_verified_export(args.output);mesh=trimesh.load(args.output/'model.glb',force='mesh',process=False);distance,_=cKDTree(original.vertices).query(mesh.vertices)
    if len(mesh.faces)!=len(original.faces) or distance.max()>2e-6 or mesh.visual.kind!='texture':raise ValueError('Dense UV export changed geometry or lost texture.')
    result=dict(source=ident,status='completed',new_neural_inference=False,geometry_reused=True,export_mode=verified['export_mode'],source_triangles=len(original.faces),exported_triangles=len(mesh.faces),
        maximum_vertex_surface_error_m=float(distance.max()),texture_size=list(mesh.visual.material.baseColorTexture.size),seconds=round(time.monotonic()-started,2),package_verified=True,
        input_sha256=baseline['input_sha256'],code_sha256={f:sha(ROOT/f) for f in ('app/mesh.py','app/reference_views.py','app/texturing.py','scripts/smoke_dense_uv.py')},
        source_unchanged=all(sha(ROOT/path)==digest for path,digest in baseline['input_sha256'].items()),artifact=str(args.output/'model.glb'),artifact_sha256=sha(args.output/'model.glb'),
        limitation='Four-cardinal basic UV projection; no face repair, wheel regularization or claim of improved paint fidelity.')
    (args.output/'report.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps({k:v for k,v in result.items() if k not in ('input_sha256','code_sha256')}),flush=True)


if __name__=='__main__':run_exclusive(main)
