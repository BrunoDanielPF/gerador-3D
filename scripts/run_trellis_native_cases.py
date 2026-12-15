"""Run one fixed native shape/appearance profile across the four development cases."""
import argparse,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
from scripts.benchmark_stage_quality import CASES,RESERVED
from scripts.experiment_projective_bands import sha,save


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True);parser.add_argument('--fisher',type=Path,required=True);args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=False)
    pilot=json.loads((args.fisher/'report.json').read_text());prefetch=ROOT/'data/experiments/trellis-cpp-prefetch-f16-v1/report.json'
    if pilot['status']!='completed' or pilot['attention_backend']!='plain' or pilot['storage_precision']!='f16':raise ValueError('Completed base-profile plain-attention pilot required.')
    manifest=dict(status='running',conditioning_roles=['front'],placement_roles=['front','left','back','right'],reserved_roles=list(RESERVED),steps=12,seed=12345,resolution=512,texture_resolution=512,atlas=1024,uv='box',reduction=False,keep_components=True,storage_profile='base-f16',attention='plain',existing_fisher_reused=True,known_development_cases=True,applied_to_production=False,criteria=dict(minimum_gain_fraction=.1,minimum_gain_pixels=.2,maximum_per_view_iou_loss=.005,maximum_per_view_contour_regression=.05,minimum_improved_cases=3),input_sha256={str(args.fisher/'report.json'):sha(args.fisher/'report.json'),str(prefetch):sha(prefetch)},code_sha256={p:sha(ROOT/p) for p in ('scripts/run_trellis_native_cases.py','scripts/smoke_trellis_cpp.py')},limitation='Single-front native generator versus previous four-view masters; pragmatic comparison, not equal conditioning. Existing fixed cameras favor previous masters. Color comparisons across different shapes conflate registration, geometry and appearance. No candidate adoption from successful execution.')
    save(args.output/'manifest.json',manifest);results={}
    for case in CASES:
        folder=args.fisher if case=='fisher' else args.output/case
        if case!='fisher':
            with (args.output/f'{case}.log').open('w',encoding='utf-8') as log:
                result=subprocess.run([sys.executable,str(ROOT/'scripts/smoke_trellis_cpp.py'),'--case',case,'--attention','plain','--prefetch',str(prefetch),'--output',str(folder)],cwd=ROOT,stdout=log,stderr=subprocess.STDOUT)
            if result.returncode:raise RuntimeError(f'{case} failed; preserve output and inspect log.')
        record=json.loads((folder/'report.json').read_text())
        if record['status']!='completed' or record['attention_backend']!='plain' or record['storage_precision']!='f16':raise ValueError('Protocol mismatch.')
        for path,digest in record['input_sha256'].items():
            if sha(ROOT/path)!=digest:raise ValueError('Input drift.')
        if sha(folder/'model.glb')!=record['output_sha256']['model.glb']:raise ValueError('Output drift.')
        results[case]=dict(folder=str(folder),report_sha256=sha(folder/'report.json'));save(args.output/'summary.json',results);print(case,'COMPLETE',flush=True)
    manifest.update(status='completed',source_unchanged=all(sha(ROOT/p)==d for p,d in manifest['input_sha256'].items()));save(args.output/'manifest.json',manifest)


if __name__=='__main__':main()
