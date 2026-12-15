"""Fetch a pinned portable C++ runtime and Q8 research models inside the workspace."""
import argparse,hashlib,json,shutil,subprocess,sys,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import requests
from huggingface_hub import HfApi,snapshot_download
from scripts.experiment_projective_bands import sha,save

TAG='v0.8.1'
SOURCE_REVISION='c0bed38c1578f7e36e3e50c8ff1e38fa0d47583f'
MODEL_REVISION='b351a711f70feb136c98297c501a69b28586e594'
ASSET='trellis-cuda12-windows-x64.zip'
ASSET_SHA='8b948b62fc857cab0e064d0962b9f7961a246620bddabbc8a0c00521db78dfb5'
MODELS=('dinov3.gguf','ss_flow.gguf','ss_dec.gguf','shape_flow_512.gguf','shape_dec.gguf','tex_flow_512.gguf','tex_dec.gguf')


def digest(path):
    with Path(path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=False)
    if subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT/'vendor/trellis-cpp',text=True).strip()!=SOURCE_REVISION:raise ValueError('Source revision mismatch.')
    info=HfApi().model_info('ilintar/trellis2-gguf',revision=MODEL_REVISION,files_metadata=True);selected=[x for x in info.siblings if x.rfilename in ['q8/'+n for n in MODELS] or x.rfilename=='README.md']
    if len(selected)!=len(MODELS)+1:raise ValueError('Incomplete pinned Q8 model set.')
    total=sum(x.size for x in selected)
    if shutil.disk_usage(ROOT).free<total+22*1024**3:raise ValueError('Insufficient bounded storage.')
    response=requests.get(f'https://api.github.com/repos/pwilkin/trellis.cpp/releases/tags/{TAG}',timeout=30);response.raise_for_status();asset=next(a for a in response.json()['assets'] if a['name']==ASSET)
    if asset.get('digest')!='sha256:'+ASSET_SHA:raise ValueError('Published runtime digest changed.')
    report=dict(status='downloading_runtime',source_revision=SOURCE_REVISION,runtime_tag=TAG,runtime_asset=ASSET,runtime_sha256=ASSET_SHA,model_repo='ilintar/trellis2-gguf',model_revision=MODEL_REVISION,quantization='q8',model_bytes=total,model_license=info.card_data.get('license'),model_files=[dict(name=x.rfilename,bytes=x.size) for x in selected],code_sha256={str(Path(__file__).relative_to(ROOT)):sha(Path(__file__))},production_dependencies_changed=False,system_installer_executed=False)
    save(args.output/'report.json',report)
    try:
        archive=args.output/ASSET
        with requests.get(asset['browser_download_url'],stream=True,timeout=60) as download:
            download.raise_for_status()
            with archive.open('wb') as file:
                for block in download.iter_content(1024*1024):file.write(block)
        if archive.stat().st_size!=asset['size'] or digest(archive)!=ASSET_SHA:raise ValueError('Portable archive integrity mismatch.')
        destination=(ROOT/'vendor/trellis-cpp-runtime-v0.8.1-cuda12').resolve();destination.mkdir(exist_ok=False)
        with zipfile.ZipFile(archive) as bundle:
            for entry in bundle.infolist():
                target=(destination/entry.filename).resolve()
                if not target.is_relative_to(destination) or (entry.external_attr>>16)&0o170000==0o120000:raise ValueError('Unsafe archive path.')
            bundle.extractall(destination)
        executables=list(destination.rglob('trellis-cli.exe'))
        if len(executables)!=1:raise ValueError('Exactly one CLI required.')
        report.update(status='downloading_models',runtime_cli=str(executables[0]));save(args.output/'report.json',report)
        cache=Path(snapshot_download('ilintar/trellis2-gguf',revision=MODEL_REVISION,allow_patterns=[x.rfilename for x in selected],max_workers=2))
        report.update(status='completed',model_directory=str(cache/'q8'),model_sha256={x.rfilename:digest(cache/x.rfilename) for x in selected},runtime_files_sha256={str(p.relative_to(destination)):digest(p) for p in destination.rglob('*') if p.is_file()})
    except Exception as error:
        report.update(status='failed',reason=f'{type(error).__name__}: {error}');save(args.output/'report.json',report);raise
    save(args.output/'report.json',report);print('PORTABLE PREFETCH COMPLETED',report['runtime_cli'],report['model_directory'],flush=True)


if __name__=='__main__':main()
