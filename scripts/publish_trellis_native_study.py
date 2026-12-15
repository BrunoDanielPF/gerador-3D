"""Curate real native appearance trials; never publish weights or executables."""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
from PIL import Image
from scripts.experiment_projective_bands import sha,save
from scripts.benchmark_stage_quality import CASES


def checked(path):
    record=json.loads(path.read_text())
    if record.get('status')!='completed':raise ValueError('Incomplete evidence: '+str(path))
    for key in ('input_sha256','code_sha256'):
        for filename,digest in record.get(key,{}).items():
            source=ROOT/filename
            if sha(source)!=digest:
                snapshot=path.parent/'source-snapshot.py'
                if key!='code_sha256' or source.name!='smoke_trellis_cpp.py' or not snapshot.exists() or sha(snapshot)!=digest:raise ValueError('Evidence drift: '+filename)
    return record


def main():
    images=ROOT/'docs/images/native-appearance';images.mkdir(parents=True,exist_ok=True);sources={};reports=ROOT/'docs/experimentos';snapshots=reports/'sources';snapshots.mkdir(exist_ok=True)
    def publish_image(source,name):
        target=images/name
        with Image.open(source) as image:image.save(target,quality=92)
        sources[str(target.relative_to(ROOT))]=dict(source=str(source.relative_to(ROOT)),source_sha256=sha(source),published_sha256=sha(target))
    pilots={}
    for name in ('trellis-cpp-fisher-v1','trellis-cpp-fisher-v2','trellis-cpp-fisher-v3'):
        folder=ROOT/'data/experiments'/name;record=checked(folder/'report.json')
        for filename,digest in record['output_sha256'].items():
            if sha(folder/filename)!=digest:raise ValueError('Native output drift.')
        snapshot=folder/'source-snapshot.py'
        if sha(snapshot)!=record['code_snapshot_sha256']:raise ValueError('Pilot snapshot drift.')
        (snapshots/f'{name}.py.txt').write_bytes(snapshot.read_bytes());pilots[name]=record
    save(reports/'native-appearance-pilots-2026-12-15.json',pilots)
    for name in ('trellis-cpp-prefetch-v1','trellis-cpp-prefetch-f16-v1'):
        save(reports/f'{name}-2026-12-15.json',checked(ROOT/'data/experiments'/name/'report.json'))
    for name in ('trellis-native-appearance-v1','trellis-uv-frozen-v1','trellis-uv-measured-v1','trellis-native-cases-v1','trellis-native-evaluated-v1','trellis-native-shared-cameras-v2'):
        folder=ROOT/'data/experiments'/name;manifest_path=folder/'manifest.json';record_path=folder/'report.json';payload={}
        if manifest_path.exists():payload['manifest']=checked(manifest_path)
        if record_path.exists():
            record=json.loads(record_path.read_text());payload['report']=checked(record_path) if 'status' in record else record
        if (folder/'summary.json').exists():payload['summary']=json.loads((folder/'summary.json').read_text())
        if (folder/'protocol.json').exists():payload['protocol']=json.loads((folder/'protocol.json').read_text())
        save(reports/f'{name}-2026-12-15.json',payload)
    superseded=ROOT/'data/experiments/trellis-native-shared-cameras-v1';protocol=json.loads((superseded/'protocol.json').read_text());snapshot=superseded/'source-snapshot.py'
    if sha(snapshot)!=protocol['code_sha256']['scripts/audit_trellis_shared_cameras.py']:raise ValueError('Superseded registration source drift.')
    (snapshots/'trellis-cameras-registration-v1.py.txt').write_bytes(snapshot.read_bytes());save(reports/'trellis-native-camera-registration-v1-superseded.json',dict(protocol=protocol,status='superseded_without_execution',reason='Before score inspection, review identified indexed UV closure as an invalid topology gate. V2 separates exact-position topology inspection from the silhouette gate and keeps adoption false. No inference or camera fit was executed by V1.'))
    for name,target in [('trellis-native-appearance-v1','field-versus-native-uv.webp'),('trellis-uv-measured-v1','frozen-uv.webp')]:publish_image(ROOT/'data/experiments'/name/'comparison.jpg',target)
    evaluated=ROOT/'data/experiments/trellis-native-evaluated-v1';runs=json.loads((ROOT/'data/experiments/trellis-native-cases-v1/summary.json').read_text())
    for case in CASES:
        folder=ROOT/runs[case]['folder'];record=checked(folder/'report.json')
        if sha(folder/'model.glb')!=record['output_sha256']['model.glb']:raise ValueError('Four-class mesh drift.')
        publish_image(evaluated/case/'comparison.jpg',f'{case}-geometry-color.webp')
        publish_image(ROOT/'data/experiments/trellis-native-shared-cameras-v2'/case/'comparison.jpg',f'{case}-shared-cameras.webp')
    save(images/'sources.json',sources)


if __name__=='__main__':main()
