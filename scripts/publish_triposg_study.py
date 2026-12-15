"""Publish real TripoSG trials, failures and matched camera evaluation."""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
from PIL import Image
from scripts.experiment_projective_bands import sha,save
from scripts.benchmark_stage_quality import CASES


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--experiment',type=Path,default=ROOT/'data/experiments/triposg-benchmark-v1');parser.add_argument('--shared',type=Path,default=ROOT/'data/experiments/triposg-shared-cameras-v1');args=parser.parse_args();destination=ROOT/'docs/images/triposg-study';destination.mkdir(parents=True,exist_ok=True);sources={}
    for key,folder in [('geometry',args.experiment),('shared',args.shared)]:
        manifest=json.loads((folder/'manifest.json').read_text());results=json.loads((folder/'summary.json').read_text())
        if manifest['status']!='completed' or not manifest['source_unchanged']:raise ValueError('Complete preserved inputs required.')
        for path,digest in {**manifest['input_sha256'],**manifest['code_sha256']}.items():
            if sha(ROOT/path)!=digest:raise ValueError('Evidence drift: '+path)
        save(ROOT/'docs/experimentos'/f'triposg-{key}-2026-12-15.json',dict(manifest=manifest,results=results))
        for case in CASES:
            report=results[case]
            if report['status']!='completed':continue
            if key=='geometry' and sha(folder/case/'native.glb')!=report['native_sha256']:raise ValueError('Native geometry drift.')
            images=[('comparison.jpg',f'{case}-{key}.webp')]
            if key=='geometry' and case!='chest':images.append(('head-comparison.jpg',f'{case}-head.webp'))
            for filename,name in images:
                source=folder/case/filename;target=destination/name
                with Image.open(source) as image:image.save(target,quality=92)
                sources[str(target.relative_to(ROOT))]=dict(source=str(source.relative_to(ROOT)),source_sha256=sha(source),published_sha256=sha(target))
    pilot_reports={}
    for name in ('triposg-fisher-v1','triposg-fisher-v2'):
        folder=ROOT/'data/experiments'/name;report=json.loads((folder/'report.json').read_text())
        for path,digest in report['input_sha256'].items():
            if sha(ROOT/path)!=digest:raise ValueError('Pilot input drift.')
        if name.endswith('v1'):
            snapshots=ROOT/'docs/experimentos/sources';snapshots.mkdir(exist_ok=True)
            for filename,digest in report['failed_source_sha256'].items():
                source=folder/filename
                if sha(source)!=digest:raise ValueError('Failure source drift.')
                (snapshots/(filename+'.txt')).write_bytes(source.read_bytes())
        else:
            if sha(folder/'native.glb')!=report['output_sha256']:raise ValueError('Pilot mesh drift.')
            for path,digest in report['code_sha256'].items():
                if sha(ROOT/path)!=digest:raise ValueError('Pilot code drift.')
        pilot_reports[name]=report
    save(ROOT/'docs/experimentos/triposg-pilots-2026-12-15.json',pilot_reports)
    prefetch=ROOT/'data/experiments/triposg-prefetch-v1/report.json';record=json.loads(prefetch.read_text())
    if record['status']!='completed':raise ValueError('Checkpoint fetch incomplete.')
    save(ROOT/'docs/experimentos/triposg-checkpoint-2026-12-15.json',record);save(destination/'sources.json',sources)


if __name__=='__main__':main()
