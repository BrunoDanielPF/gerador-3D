"""Publish real shape/paint trials and explicitly separate metric/visual gates."""
import json,hashlib,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
from PIL import Image
from scripts.benchmark_stage_quality import CASES


def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    body=ROOT/'data/experiments/master-obliques-v4';head=ROOT/'data/experiments/regional-head-v3';transfer=ROOT/'data/experiments/regional-transfer-v1';output=ROOT/'docs/images/master-obliques';output.mkdir(parents=True,exist_ok=True)
    bodies=json.loads((body/'summary.json').read_text(encoding='utf-8'));heads=json.loads((head/'summary.json').read_text(encoding='utf-8'));transfers=json.loads((transfer/'summary.json').read_text(encoding='utf-8'));manifest=json.loads((body/'manifest.json').read_text(encoding='utf-8'))
    if manifest['status']!='completed' or any(set(data)!=set(CASES) for data in (bodies,heads,transfers)):raise ValueError('Completed four-case reports required.')
    for f,value in manifest['code_sha256'].items():
        if sha(ROOT/f)!=value:raise ValueError('Executed shape/paint source differs: '+f)
    sources={};cases={}
    for case,ident in CASES.items():
        b,h,t=bodies[case],heads[case],transfers[case]
        if any(r['source']!=ident or not r['source_unchanged'] for r in (b,h,t)):raise ValueError('Mismatched or changed input case.')
        for f,value in b['input_sha256'].items():
            if sha(ROOT/f)!=value:raise ValueError('Input drift: '+f)
        for role,value in h.get('conditioning_sha256',{}).items():
            if sha(head/case/'conditioning'/f'{role}.png')!=value:raise ValueError('Conditioning crop drift.')
        if h.get('inference_reused_from') and sha(ROOT/Path(h['inference_reused_from'])/'head-raw.glb')!=h['reused_raw_sha256']:raise ValueError('Reused neural volume drift.')
        review=dict(approved=False,method='Inspection of actual rendered comparisons during development; not an automated semantic model.',reason='Not a validated isolated head case.')
        if case=='fisher':review['reason']='Regressions in reserved views and extraneous geometry beneath the chin; no complete-head replacement.'
        if case=='capy':review['reason']='Masked contour gate passes, but the regional prior omits ears/accessories. Metric acceptance is not complete-head approval.'
        cases[case]=dict(source=ident,shape=b['shape'],paint=b['paint'],regional_head=h,regional_visual_review=review,transfer=t,input_sha256=b['input_sha256'],reports_sha256={str(p.relative_to(ROOT)).replace('\\','/'):sha(p) for p in (body/case/'report.json',head/case/'report.json',transfer/case/'report.json')})
        images=[(body/case/'shape-comparison.jpg','shape'),(body/case/'paint-left-comparison.jpg','paint-left'),(body/case/'paint-right-comparison.jpg','paint-right'),(head/case/'comparison.jpg','regional-head'),(head/case/'conditioning.jpg','conditioning'),(transfer/case/'comparison.jpg','transfer')]
        for source,kind in images:
            if not source.exists():continue
            filename=case+'-'+kind+'.webp';Image.open(source).save(output/filename,quality=90,method=6);sources[filename]=dict(source=str(source.relative_to(ROOT)).replace('\\','/'),sha256=sha(source),description='Real rendered experimental comparison or actual source crop; refused/unpromoted candidates.')
    result=dict(cases=cases,body_manifest=manifest,regional_code_sha256={f:sha(ROOT/f) for f in ('app/head_crops.py','app/regional_transfer.py','scripts/experiment_regional_head.py','scripts/experiment_regional_transfer.py')},head_baseline_correction='Projection-clipped v1 baseline discarded; continuous neck-cut v3 baseline used. Raw neural outputs reused and conditioning hashes verified.',applied_to_final_model=False,known_development_cases=True,curation_code_sha256=sha(__file__))
    (ROOT/'docs/experimentos/master-obliques-2026-12-11.json').write_text(json.dumps(result,indent=2,allow_nan=False),encoding='utf-8');(output/'sources.json').write_text(json.dumps(sources,indent=2),encoding='utf-8');print(json.dumps(dict(cases=list(cases),images=len(sources),source_hashes_verified=True)))


if __name__=='__main__':main()
