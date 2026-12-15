"""Isolated native geometry/appearance pilot, with raw outputs and no face-budget reduction."""
import argparse,hashlib,json,os,subprocess,sys,threading,time
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import psutil,trimesh
from PIL import Image
from app.reconstruction_engines import prepare_single_reference
from app.generation_lock import run_exclusive
from scripts.benchmark_stage_quality import CASES
from scripts.experiment_projective_bands import sha,save


def digest(path):
    with Path(path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--case',choices=list(CASES),default='fisher');parser.add_argument('--output',type=Path,required=True);parser.add_argument('--attention',choices=['flash','plain'],default='flash');parser.add_argument('--prefetch',type=Path,default=ROOT/'data/experiments/trellis-cpp-prefetch-v1/report.json');parser.add_argument('--seed',type=int,choices=(12345,42),default=12345);args=parser.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=False)
    (out/'source-snapshot.py').write_bytes(Path(__file__).read_bytes())
    prefetch_path=args.prefetch.resolve();prefetch=json.loads(prefetch_path.read_text())
    if prefetch['status']!='completed' or prefetch['runtime_tag']!='v0.8.1' or prefetch['quantization'] not in ('q8','f16'):raise ValueError('Completed pinned runtime and known storage profile required.')
    runtime=Path(prefetch['runtime_cli']);runtime_root=runtime.parent;models=Path(prefetch['model_directory'])
    for path,expected in prefetch['runtime_files_sha256'].items():
        if digest(runtime_root/path)!=expected:raise ValueError('Portable runtime drift.')
    checkpoint=models.parent if prefetch['quantization']=='q8' else models
    for path,expected in prefetch['model_sha256'].items():
        if digest(checkpoint/path)!=expected:raise ValueError('Model drift.')
    source=ROOT/'data/models'/CASES[args.case]/'references/front.png';image=prepare_single_reference(Image.open(source).convert('RGBA'));image.save(out/'conditioning.png');target=out/'model.glb'
    argv=[str(runtime),str(out/'conditioning.png'),str(target),'--models',str(models),'--model','trellis','--res','512','--tex-res','512','--steps','12','--seed',str(args.seed),'--decim','0','--atlas','1024','--webp','off','--box-uv','--dump-bg','--dump-slat','--gpu','0','--require-gpu','--threads','8','--verbose']
    if args.attention=='plain':argv.append('--no-fa')
    extra=dict(TRELLIS_DUMP_POST=str(out/'raw.post'),TRELLIS_DUMP_DECMESH=str(out/'decoded-mesh.bin'),TRELLIS_RETOPO_KEEP_COMPONENTS='1')
    report=dict(status='running',case=args.case,source=CASES[args.case],input_sha256={str(source):sha(source),str(out/'conditioning.png'):sha(out/'conditioning.png'),str(prefetch_path):sha(prefetch_path)},code_sha256={str(Path(__file__).relative_to(ROOT)):sha(Path(__file__))},code_snapshot_sha256=sha(out/'source-snapshot.py'),attention_backend=args.attention,storage_precision=prefetch['quantization'],argv=argv,child_environment=extra,applied_to_production=False,compatibility_pilot_only=True,
        limitation='Native shape and appearance generation in a community TRELLIS.2 runtime. Full face count retained; native weld/hole-fill/remesh still occurs and raw outputs are saved separately. Box UV/1024 atlas is a compatibility pilot, not final texture quality, anatomy approval or equivalent reference-view fitting.')
    save(out/'report.json',report);stop=threading.Event();samples=[];started=time.monotonic();process=None
    def monitor():
        while not stop.wait(1):
            record=dict(seconds=round(time.monotonic()-started,1))
            try:
                owner=psutil.Process(process.pid);record['rss_bytes']=owner.memory_info().rss
            except psutil.Error:pass
            try:
                result=subprocess.run(['nvidia-smi','--query-gpu=memory.used','--format=csv,noheader,nounits'],capture_output=True,text=True,timeout=5,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                if result.returncode==0:record['device_memory_mib']=int(result.stdout.splitlines()[0].strip())
            except (OSError,ValueError,subprocess.TimeoutExpired):pass
            samples.append(record)
    try:
        process=subprocess.Popen(argv,cwd=out,env={**os.environ,**extra},stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace',bufsize=1,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0));report.update(pid=process.pid,process_creation_time=psutil.Process(process.pid).create_time());save(out/'report.json',report);thread=threading.Thread(target=monitor,daemon=True);thread.start()
        with (out/'native.log').open('w',encoding='utf-8') as log:
            for line in process.stdout:
                log.write(line);log.flush()
                if any(token in line.lower() for token in ('/7]','done in','error','failed','memory','out of','cuda','->',' step ')):print(line.rstrip(),flush=True)
        code=process.wait();stop.set();thread.join(timeout=6);report.update(exit_code=code,seconds=round(time.monotonic()-started,2),resource_samples=samples,peak_device_memory_mib=max((s.get('device_memory_mib',0) for s in samples),default=None),peak_process_rss_bytes=max((s.get('rss_bytes',0) for s in samples),default=None))
        if code!=0 or not target.exists():raise RuntimeError(f'Native pilot failed with exit code {code}; inspect native.log.')
        scene=trimesh.load(target,force='scene',process=False);report.update(status='completed',triangles=sum(len(m.faces) for m in scene.geometry.values()),mesh_primitives=len(scene.geometry),textured_primitives=sum(getattr(m.visual,'kind',None)=='texture' for m in scene.geometry.values()),output_sha256={p.name:digest(p) for p in out.iterdir() if p.is_file() and p.suffix in ('.glb','.post','.bin','.png')},source_unchanged=sha(source)==report['input_sha256'][str(source)])
    except Exception as error:
        stop.set();report.update(status='failed',reason=f'{type(error).__name__}: {error}')
        if process is not None and process.poll() is not None:report['exit_code']=process.returncode
        save(out/'report.json',report);raise
    save(out/'report.json',report);print('NATIVE PILOT COMPLETED',report['triangles'],report['textured_primitives'],flush=True)


if __name__=='__main__':run_exclusive(main)
