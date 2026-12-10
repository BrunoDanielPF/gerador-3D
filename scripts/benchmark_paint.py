"""Experimental four-view paint benchmark; never replaces a delivered model."""
import argparse, json, sys, time, traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(ROOT/'vendor/Hunyuan3D-2/hy3dgen/texgen'))
import torch
from PIL import Image,ImageDraw
from safetensors.torch import load_file
from diffusers import AutoencoderKL,UNet2DConditionModel,LCMScheduler
from accelerate import init_empty_weights
from hunyuanpaint.pipeline import HunyuanPaintPipeline
from hunyuanpaint.unet.modules import UNet2p5DConditionModel

class LocalPaintPipeline(HunyuanPaintPipeline):
    @property
    def _execution_device(self):
        # Components remain on CPU between calls; inference tensors belong on CUDA.
        return torch.device('cuda')

def main():
    p=argparse.ArgumentParser();p.add_argument('job',type=Path);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--reference-strength',type=float,default=1.0)
    args=p.parse_args();args.output.mkdir(parents=True,exist_ok=True)
    report={'revision':'9cd649ba6913f7a852e3286bad86bfa9a2d83dcf','seed':12345,'resolution':512,
            'method':'four joint geometry-conditioned views; alternating CPU-offloaded UNet streams',
            'actual_turbo_steps':10,'reference_strength':args.reference_strength}
    started=time.perf_counter()
    try:
        path=Path.home()/'.cache/huggingface/hub/models--tencent--Hunyuan3D-2/snapshots'/report['revision']/'hunyuan3d-paint-v2-0-turbo'
        print('Loading paint weights on CPU',flush=True)
        config=json.loads((path/'unet/config.json').read_text())
        with init_empty_weights():
            unet=UNet2p5DConditionModel(UNet2DConditionModel.from_config(config))
        state=load_file(str(path/'unet/diffusion_pytorch_model.safetensors'))
        # Safetensors also contains an optional IP-adapter absent from the official
        # dual-stream reference-attention architecture. Validate every excluded key.
        expected=set(unet.state_dict());extra=set(state)-expected
        assert all(k.startswith('unet.image_proj_model.') or k.endswith(('.attn2.to_k_ip.weight','.attn2.to_v_ip.weight')) for k in extra),extra
        report['unused_optional_ip_adapter_keys']=sorted(extra)
        unet.load_state_dict({k:v for k,v in state.items() if k in expected},strict=True,assign=True)
        del state
        unet=unet.half().eval()
        vae=AutoencoderKL.from_pretrained(str(path/'vae'),torch_dtype=torch.float16,use_safetensors=False).eval().to('cuda')
        vae.enable_slicing();vae.enable_tiling()
        scheduler=LCMScheduler.from_pretrained(str(path/'scheduler'),timestep_spacing='trailing')
        pipe=LocalPaintPipeline(vae,None,None,unet,scheduler,None);pipe.set_turbo(True)
        # Only one stream is resident at a time. VAE is small and needed via encode/decode methods.
        def activate(module,args,kwargs,other):
            other.to('cpu');torch.cuda.empty_cache();module.to('cuda')
            # Preserve the mutable reference-attention cache dictionary identity.
            # accelerate.send_to_device recursively copies it, losing writes from the reference stream.
            return tuple(v.to('cuda') if torch.is_tensor(v) else v for v in args),{
                k:v.to('cuda') if torch.is_tensor(v) else v for k,v in kwargs.items()}
        unet.unet_dual.register_forward_pre_hook(lambda m,a,k:activate(m,a,k,unet.unet),with_kwargs=True)
        unet.unet.register_forward_pre_hook(lambda m,a,k:activate(m,a,k,unet.unet_dual),with_kwargs=True)
        # Decode is a method rather than forward: release the last UNet before VAE decoding.
        original_decode=vae.decode
        def decode(*a,**kw):
            unet.unet.to('cpu');unet.unet_dual.to('cpu');torch.cuda.empty_cache()
            return original_decode(*a,**kw)
        vae.decode=decode
        cameras=json.loads((args.output/'cameras.json').read_text())['views']
        normals=[Image.open(args.output/f'normal-{v.get("tag",str(v["azimuth"]))}.png').convert('RGB') for v in cameras]
        positions=[Image.open(args.output/f'position-{v.get("tag",str(v["azimuth"]))}.png').convert('RGB') for v in cameras]
        report['views']=len(cameras)
        reference=Image.open(args.job/'reference.png').convert('RGBA').resize((512,512),Image.Resampling.LANCZOS)
        torch.manual_seed(report['seed']);torch.cuda.reset_peak_memory_stats()
        print('Generating four views',flush=True)
        with torch.inference_mode():
            result=pipe(image=reference,normal_imgs=[normals],position_imgs=[positions],
                        camera_info_gen=[[v['camera_id'] for v in cameras]],camera_info_ref=[[0]],
                        num_in_batch=len(cameras),num_inference_steps=10,guidance_scale=2,width=512,height=512,ref_scale=args.reference_strength)
        canvas=Image.new('RGB',(512*len(cameras),550),'#151923');draw=ImageDraw.Draw(canvas)
        for i,(view,img) in enumerate(zip(cameras,result.images)):
            img.save(args.output/f'paint-{view.get("tag",str(view["azimuth"]))}.png');canvas.paste(img,(i*512,38))
            draw.text((i*512+15,12),f"Generated azimuth {view['azimuth']} elevation {view['elevation']}",fill='white')
        canvas.save(args.output/'paint-views.png');report['status']='complete'
        report['peak_cuda_mb']=torch.cuda.max_memory_allocated()/1024**2
    except Exception as error:
        report.update(status='failed',error=str(error),traceback=traceback.format_exc())
        traceback.print_exc()
    finally:
        report['seconds']=time.perf_counter()-started
        (args.output/'benchmark.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
        print(json.dumps(report,indent=2),flush=True)
    return 0 if report['status']=='complete' else 1

if __name__=='__main__':sys.exit(main())
