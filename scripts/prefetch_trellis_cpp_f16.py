"""Fetch the base GGUF tensors to isolate Q8 storage effects, reusing the pinned runtime."""
import argparse,json,shutil,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
from huggingface_hub import HfApi,snapshot_download
from scripts.prefetch_trellis_cpp import MODEL_REVISION,MODELS,digest
from scripts.experiment_projective_bands import sha,save


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=False)
    parent_path=ROOT/'data/experiments/trellis-cpp-prefetch-v1/report.json';parent=json.loads(parent_path.read_text())
    if parent['status']!='completed':raise ValueError('Pinned portable runtime required.')
    info=HfApi().model_info('ilintar/trellis2-gguf',revision=MODEL_REVISION,files_metadata=True);files=[f for f in info.siblings if f.rfilename in MODELS or f.rfilename=='README.md'];total=sum(f.size for f in files)
    if len(files)!=8 or shutil.disk_usage(ROOT).free<total+20*1024**3:raise ValueError('Complete checkpoint and bounded storage required.')
    report={**{k:parent[k] for k in ('runtime_cli','runtime_tag','runtime_sha256','runtime_files_sha256','source_revision','model_repo','model_revision')},'status':'downloading_models','quantization':'f16','model_bytes':total,'parent_report_sha256':sha(parent_path),'model_license':info.card_data.get('license'),'code_sha256':{str(Path(__file__).relative_to(ROOT)):sha(Path(__file__))},'production_dependencies_changed':False,'system_installer_executed':False}
    save(args.output/'report.json',report)
    try:
        cache=Path(snapshot_download('ilintar/trellis2-gguf',revision=MODEL_REVISION,allow_patterns=[f.rfilename for f in files],max_workers=2));report.update(status='completed',model_directory=str(cache),model_sha256={f.rfilename:digest(cache/f.rfilename) for f in files})
    except Exception as error:
        report.update(status='failed',reason=f'{type(error).__name__}: {error}');save(args.output/'report.json',report);raise
    save(args.output/'report.json',report);print('BASE TENSORS FETCHED',total,flush=True)


if __name__=='__main__':main()
