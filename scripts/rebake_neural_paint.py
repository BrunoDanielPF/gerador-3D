"""Change only UV bake resolution using the six frozen neural images."""
import argparse,hashlib,json,shutil,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'vendor/Hunyuan3D-2'))
import numpy as np
import torch
from PIL import Image
from app.asset_attributes import load_paint_mesh,replace_base_color_texture
from app.experimental_rasterizer import make_paint_renderer
from app.generation_lock import run_exclusive


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('experiment',type=Path);p.add_argument('--output',type=Path,required=True);p.add_argument('--resolution',type=int,choices=[1024,2048],default=2048);args=p.parse_args()
    prior=json.loads((args.experiment/'report.json').read_text(encoding='utf-8'))
    if not prior.get('neural_inference_completed'):raise ValueError('A completed neural generation is required.')
    source=ROOT/'data/models'/prior['source'];raw=source/'model.glb';digest=hashlib.sha256(raw.read_bytes()).hexdigest()
    if digest!=prior['source_sha256']:raise ValueError('Frozen geometry source no longer matches.')
    out=args.output;out.mkdir(parents=True,exist_ok=False);start=time.monotonic();torch.cuda.reset_peak_memory_stats()
    report=dict(prior);report.update(texture_size=args.resolution,rebake_from=args.experiment.name,
        neural_inference_reused=True,new_neural_inference_executed=False,candidate_written=False,
        prior_neural_paint_seconds=prior.get('neural_paint_seconds'),neural_paint_seconds=0)
    try:
        from hy3dgen.texgen.pipelines import Hunyuan3DPaintPipeline,Hunyuan3DTexGenConfig
        renderer=make_paint_renderer(default_resolution=prior['render_size'],texture_size=args.resolution,device='cuda')
        renderer.load_mesh(load_paint_mesh(raw))
        shell=Hunyuan3DPaintPipeline.__new__(Hunyuan3DPaintPipeline);shell.render=renderer;shell.config=Hunyuan3DTexGenConfig('unused','unused','hunyuan3d-paint-v2-0-turbo')
        views=[];hashes={}
        for i in range(6):
            name=f'generated-{i}.png';path=args.experiment/name;hashes[name]=hashlib.sha256(path.read_bytes()).hexdigest();views.append(Image.open(path).convert('RGB'));shutil.copyfile(path,out/name)
        shutil.copyfile(args.experiment/'controls.jpg',out/'controls.jpg')
        texture,mask=shell.bake_from_multiview(views,[0,0,0,0,90,-90],[0,90,180,270,0,180],[1,.1,.5,.1,.05,.05],method='fast')
        Image.fromarray((mask.squeeze(-1).cpu().numpy()*255).astype('uint8')).save(out/'trust-mask.png')
        texture=shell.texture_inpaint(texture,(mask.squeeze(-1).cpu().numpy()*255).astype('uint8'))
        renderer.set_texture(texture);image=renderer.save_mesh().visual.material.image
        image.save(out/'candidate-texture.png');replace_base_color_texture(raw,out/'candidate.glb',image)
        report.update(candidate_written=True,generated_images_sha256=hashes,
            generated_images_unchanged=all(hashlib.sha256((args.experiment/n).read_bytes()).hexdigest()==v for n,v in hashes.items()))
    except Exception as error:
        report.update(error_type=type(error).__name__,error=str(error));raise
    finally:
        report.update(seconds=round(time.monotonic()-start,2),peak_allocated_mb=torch.cuda.max_memory_allocated()/1024**2,
            peak_reserved_mb=torch.cuda.max_memory_reserved()/1024**2,source_unchanged=hashlib.sha256(raw.read_bytes()).hexdigest()==digest)
        (out/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report),flush=True)


if __name__=='__main__':run_exclusive(main)
