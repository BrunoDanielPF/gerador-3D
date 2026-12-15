"""Execute a pinned dense TripoSG pilot; no production model is replaced."""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
from PIL import Image
from app.triposg_control import reconstruct_triposg
from app.reconstruction_engines import prepare_single_reference
from app.generation_lock import run_exclusive
from scripts.benchmark_stage_quality import CASES
from scripts.experiment_projective_bands import sha,save


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--case',choices=list(CASES),required=True);parser.add_argument('--output',type=Path,required=True);parser.add_argument('--latent-cache',type=Path);args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=False)
    source=ROOT/'data/models'/CASES[args.case]/'references/front.png';image=prepare_single_reference(Image.open(source).convert('RGBA'));image.save(args.output/'conditioning.png')
    report=dict(status='running',case=args.case,source=str(source),input_sha256={str(source):sha(source),str(args.output/'conditioning.png'):sha(args.output/'conditioning.png')},code_sha256={p:sha(ROOT/p) for p in ('app/triposg_control.py','scripts/smoke_triposg_control.py','app/reconstruction_engines.py')},applied_to_production=False)
    if args.latent_cache is not None:
        parent=json.loads((args.latent_cache.parent/'report.json').read_text())
        if parent['case']!=args.case or sha(args.latent_cache)!=parent['latent_sha256'] or sha(args.latent_cache.parent/'conditioning.png')!=sha(args.output/'conditioning.png'):raise ValueError('Latent source identity or conditioning drift.')
        for p in (args.latent_cache,args.latent_cache.parent/'report.json'):report['input_sha256'][str(p)]=sha(p)
    save(args.output/'report.json',report)
    try:
        mesh,stats=reconstruct_triposg(image,notify=lambda s:print(s,flush=True),latent_path=args.output/'latents.npz',cached_latents=args.latent_cache);mesh.export(args.output/'native.glb');report.update(status='completed',stats=stats,output_sha256=sha(args.output/'native.glb'),source_unchanged=sha(source)==report['input_sha256'][str(source)])
    except Exception as error:
        report.update(status='failed',reason=f'{type(error).__name__}: {error}');save(args.output/'report.json',report);raise
    save(args.output/'report.json',report);print('TRIPOSG PILOT',report['status'],stats,flush=True)


if __name__=='__main__':run_exclusive(main)
