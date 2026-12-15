"""Download a pinned public TripoSG research checkpoint; never modify production dependencies."""
import argparse,hashlib,json,sys,time,subprocess,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
from huggingface_hub import HfApi,snapshot_download
from scripts.experiment_projective_bands import sha,save

REVISION='2c1c516d22d58db486a058d98d31bb6177344e06'
VENDOR='fc5c40990181e2a756c4e0b1c2f4d6b5202faf8c'


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=False);started=time.monotonic()
    current=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT/'vendor/TripoSG',text=True).strip()
    if current!=VENDOR:raise ValueError('Unexpected research vendor revision.')
    info=HfApi().model_info('VAST-AI/TripoSG',revision=REVISION,files_metadata=True);files=[x for x in info.siblings if x.rfilename.endswith(('.json','.safetensors')) or x.rfilename=='README.md'];total=sum(x.size for x in files)
    if total>10*1024**3 or shutil.disk_usage(ROOT).free<total+20*1024**3:raise ValueError('Insufficient bounded research storage.')
    report=dict(status='downloading',repo='VAST-AI/TripoSG',revision=REVISION,vendor_revision=VENDOR,files=[dict(name=x.rfilename,bytes=x.size) for x in files],total_download_bytes=total,code_sha256={str(Path(__file__).relative_to(ROOT)):sha(Path(__file__))},license=info.card_data.get('license'),production_dependencies_changed=False)
    save(args.output/'report.json',report)
    try:
        path=Path(snapshot_download('VAST-AI/TripoSG',revision=REVISION,allow_patterns=[x.rfilename for x in files],max_workers=2));report.update(status='completed',cache_path=str(path),file_sha256={x.rfilename:sha(path/x.rfilename) for x in files},seconds=round(time.monotonic()-started,2))
    except Exception as error:
        report.update(status='failed',reason=f'{type(error).__name__}: {error}');save(args.output/'report.json',report);raise
    save(args.output/'report.json',report);print('PREFETCH',report['status'],total,flush=True)


if __name__=='__main__':main()
