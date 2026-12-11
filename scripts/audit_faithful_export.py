"""Verify dense export on four frozen models without rerunning neural inference."""
import argparse,hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np,trimesh
from app.mesh import export_asset
from app.model_job_state import read_verified_export
from scripts.benchmark_stage_quality import CASES


def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);args=p.parse_args();args.output.mkdir(parents=True,exist_ok=False)
    result=dict(cases={},input_sha256={},code_sha256={f:sha(ROOT/f) for f in ('app/mesh.py','app/model_job_state.py','scripts/audit_faithful_export.py')},new_neural_inference=False,appearance='Unpainted geometry controls only; UV appearance tested separately.',applied_to_originals=False)
    for case,ident in CASES.items():
        folder=ROOT/'data/models'/ident;source_path=folder/'model-high.glb';baseline=json.loads((ROOT/'data/experiments/stage-quality-v4'/case/'report.json').read_text(encoding='utf-8'))
        for path,digest in baseline['input_sha256'].items():
            if sha(ROOT/path)!=digest:raise ValueError('Frozen input changed.')
        result['input_sha256'].update(baseline['input_sha256'])
        original=trimesh.load(source_path,force='mesh',process=False);source=original.copy();source.apply_transform(trimesh.transformations.rotation_matrix(np.pi/2,[1,0,0]));meta=json.loads((folder/'metadata.json').read_text(encoding='utf-8'))
        output=args.output/case;exported=export_asset(source,output,100,meta['size_m'],False,settings=dict(export_mode='faithful'))
        verified=read_verified_export(output);model=trimesh.load(output/'model.glb',force='mesh',process=False)
        # Geometry comes from the same normalized master; tolerate float32 GLB roundoff.
        distance=np.linalg.norm(np.asarray(model.vertices)-original.vertices,axis=1)
        if len(model.faces)!=len(original.faces) or float(distance.max())>2e-6:raise ValueError('Dense geometry was changed.')
        result['cases'][case]=dict(source=ident,source_triangles=len(original.faces),exported_triangles=len(model.faces),requested_budget_ignored=100,
            maximum_vertex_error_m=float(distance.max()),lods=len(exported['lods']),source_unchanged=all(sha(ROOT/path)==digest for path,digest in baseline['input_sha256'].items()),
            package_verified=verified['export_mode']=='faithful',artifact=str(output/'model.glb'),artifact_sha256=sha(output/'model.glb'))
        print(case,result['cases'][case],flush=True)
    result['status']='completed';(args.output/'report.json').write_text(json.dumps(result,indent=2,allow_nan=False),encoding='utf-8')


if __name__=='__main__':main()
