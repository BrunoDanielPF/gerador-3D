"""Publish measured sheet-coordinate and shared-camera comparisons."""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
from PIL import Image
from scripts.experiment_projective_bands import sha,save
from scripts.benchmark_stage_quality import CASES,RESERVED


def main():
    destination=ROOT/'docs/images/camera-frames';destination.mkdir(parents=True,exist_ok=True);sources={};reports={}
    for name in ('sheet-coordinates-v2','shared-orbit-known-v1','shared-orbit-original-v1'):
        folder=ROOT/'data/experiments'/name;manifest=json.loads((folder/'manifest.json').read_text());results=json.loads((folder/'summary.json').read_text())
        if manifest['status']!='completed':raise ValueError('Unfinished study.')
        for path,digest in {**manifest['input_sha256'],**manifest['code_sha256']}.items():
            if sha(ROOT/path)!=digest:raise ValueError('Source drift: '+path)
        report=dict(manifest=manifest,results=results);reports[name]=report;save(ROOT/'docs/experimentos'/f'{name}-2026-12-12.json',report)
    failure=ROOT/'data/experiments/sheet-coordinates-v1/failure.json';failed=json.loads(failure.read_text())
    if failed['source_sha256']!=sha(failure.parent/'failed-source.py'):raise ValueError('Failure provenance drift.')
    save(ROOT/'docs/experimentos/sheet-coordinates-failed-v1-2026-12-12.json',failed)
    baseline={}
    def publish(path,name):
        target=destination/name
        with Image.open(path) as image:image.save(target,quality=91)
        sources[str(target.relative_to(ROOT))]=dict(source=str(path.relative_to(ROOT)),source_sha256=sha(path),published_sha256=sha(target))
    for case in CASES:
        stage_path=ROOT/'data/experiments/stage-quality-v4'/case/'report.json';stage=json.loads(stage_path.read_text());metrics=stage['protocols']['fixed']['master']['views']
        baseline[case]=dict(source_sha256=sha(stage_path),reserved_mean_contour_pixels=sum(metrics[r]['shape']['contour_pixels'] for r in RESERVED)/len(RESERVED),limitation='Existing per-view fitted cameras and original prepared references. Current restoration is exact translation only for all four cases, so contour units match; rasterization can change subpixel rounding. Not an independently calibrated ground truth.')
        publish(ROOT/'data/experiments/sheet-coordinates-v2'/case/'restored-sheet.jpg',f'{case}-restored.webp')
        for truth in ('perspective','parallel'):publish(ROOT/'data/experiments/shared-orbit-known-v1'/case/truth/'comparison.jpg',f'{case}-known-{truth}.webp')
        publish(ROOT/'data/experiments/shared-orbit-original-v1'/case/'drawing/comparison.jpg',f'{case}-original.webp')
    save(ROOT/'docs/experimentos/shared-orbit-baseline-2026-12-12.json',baseline);save(destination/'sources.json',sources)


if __name__=='__main__':main()
