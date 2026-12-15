"""Isolated TripoSG research adapter with component offload and bounded decoding."""
import functools,gc,subprocess,sys,time,types
from pathlib import Path
import numpy as np
import trimesh
from PIL import Image
from .reconstruction_engines import ROOT

WEIGHTS_REVISION='2c1c516d22d58db486a058d98d31bb6177344e06'
VENDOR_REVISION='fc5c40990181e2a756c4e0b1c2f4d6b5202faf8c'


def reconstruct_triposg(image,notify=print,steps=50,resolution=256,latent_path=None,cached_latents=None):
    import torch
    from huggingface_hub import snapshot_download
    if not isinstance(image,Image.Image) or image.mode!='RGBA' or steps!=50 or resolution!=256:raise ValueError('Frozen pilot requires prepared RGBA, 50 steps and extraction 256.')
    vendor=ROOT/'vendor/TripoSG';revision=subprocess.check_output(['git','rev-parse','HEAD'],cwd=vendor,text=True).strip()
    if revision!=VENDOR_REVISION:raise ValueError('Vendor revision drift.')
    if not torch.cuda.is_available():raise RuntimeError('CUDA unavailable.')
    old_path=sys.path.copy();previous=sys.modules.get('diso');shim=types.ModuleType('diso')
    class DisabledDMC:
        def __init__(self,*args,**kwargs):raise RuntimeError('DISO/flash extraction forbidden in this CPU marching-cubes pilot.')
    shim.DiffDMC=DisabledDMC;sys.modules['diso']=shim;sys.path[:0]=[str(vendor),str(vendor/'.deps')];pipe=None;started=time.monotonic();telemetry=[]
    try:
        from triposg.pipelines.pipeline_triposg import TripoSGPipeline
        cache=snapshot_download('VAST-AI/TripoSG',revision=WEIGHTS_REVISION,local_files_only=True)
        notify('Loading pinned TripoSG in CPU FP16; production models unchanged.')
        pipe=TripoSGPipeline.from_pretrained(cache,torch_dtype=torch.float16,local_files_only=True)
        pipe.model_cpu_offload_seq='image_encoder_dinov2->transformer->vae';pipe.enable_model_cpu_offload(gpu_id=0);pipe.set_progress_bar_config(disable=True)
        # Native VAE already caches latent features across query chunks. Reduce
        # only the query batch; keep token count, diffusion steps and density.
        pipe.vae._decode=functools.partial(pipe.vae._decode,num_chunks=4096)
        rgb=Image.new('RGB',image.size,'white');rgb.paste(image,mask=image.getchannel('A'));torch.cuda.reset_peak_memory_stats()
        def progress(model,index,timestep,kwargs):
            if index%10==0 or index==steps-1:
                record=dict(step=index+1,allocated_mb=round(torch.cuda.memory_allocated()/1024**2,2));telemetry.append(record);notify(f'TripoSG diffusion {index+1}/{steps}; CUDA {record["allocated_mb"]} MiB.')
            if index==steps-1 and latent_path is not None:np.savez_compressed(latent_path,latents=kwargs['latents'].detach().cpu().numpy())
            return kwargs
        notify('Generating dense master: 2048 tokens, 50 steps, CPU marching cubes; no face budget.')
        with torch.inference_mode(),torch.autocast('cuda',dtype=torch.float16):
            if cached_latents is None:
                result=pipe(image=rgb,num_inference_steps=steps,num_tokens=2048,guidance_scale=7.,generator=torch.Generator(device='cuda').manual_seed(12345),use_flash_decoder=False,dense_octree_depth=8,hierarchical_octree_depth=8,callback_on_step_end=progress);vertices,faces=result.samples[0]
            else:
                from triposg.inference_utils import hierarchical_extract_geometry
                latents=np.load(cached_latents,allow_pickle=False)['latents']
                if latents.shape!=(1,2048,64) or latents.dtype!=np.float16 or not np.isfinite(latents).all():raise ValueError('Exact finite FP16 latent layout required.')
                latents=torch.as_tensor(latents,device='cuda');notify('Reusing frozen diffusion latents; decoding only, no denoising rerun.')
                vertices,faces=hierarchical_extract_geometry(lambda points:pipe.vae.decode(latents,sampled_points=points).sample,torch.device('cuda'),bounds=(-1.005,-1.005,-1.005,1.005,1.005,1.005),dense_octree_depth=8,hierarchical_octree_depth=8)[0]
        if vertices is None or faces is None:raise RuntimeError('TripoSG did not produce an isosurface.')
        mesh=trimesh.Trimesh(np.asarray(vertices,dtype=np.float64),np.asarray(faces,dtype=np.int64),process=False)
        if len(mesh.faces)<4 or not np.isfinite(mesh.vertices).all() or mesh.extents.max()<1e-6:raise RuntimeError('Invalid TripoSG output.')
        return mesh,dict(engine='TripoSG',weights_revision=WEIGHTS_REVISION,vendor_revision=VENDOR_REVISION,steps=steps,resolution=resolution,tokens=2048,seed=12345,guidance=7.,query_chunk=4096,component_offload=True,flash_decoder=False,extraction='Native hierarchical decoder at depth 8; CPU skimage marching cubes',native_triangles=len(mesh.faces),native_axes='Unconfirmed; adapter preserves vendor coordinates.',fragment_cleanup=False,polygon_reduction=False,painting=False,denoising_executed=cached_latents is None,autocast_fp16=True,seconds=round(time.monotonic()-started,2),peak_torch_allocated_mb=round(torch.cuda.max_memory_allocated()/1024**2,2),peak_torch_reserved_mb=round(torch.cuda.max_memory_reserved()/1024**2,2),telemetry=telemetry,
            limitation='Front-only reconstruction with white background; encoder preprocessing differs from other models. Raw surface arrays preserved; the native pipeline also builds a processed mesh that this adapter does not use. No anatomy or orientation confirmation.')
    finally:
        if pipe is not None:
            for hook in getattr(pipe,'_all_hooks',[]):hook.offload()
            from accelerate.hooks import remove_hook_from_module
            for module in pipe.components.values():
                if isinstance(module,torch.nn.Module):remove_hook_from_module(module,recurse=True)
        del pipe;gc.collect();torch.cuda.empty_cache();sys.path[:]=old_path
        if previous is None:sys.modules.pop('diso',None)
        else:sys.modules['diso']=previous
