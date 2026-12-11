"""Isolated Hunyuan paint experiment on unchanged geometry/UVs; never promotes."""
import argparse,hashlib,json,sys,time,traceback,gc,uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'vendor/Hunyuan3D-2'))
import numpy as np
import torch
from PIL import Image,ImageDraw
from app.experimental_rasterizer import make_paint_renderer
from app.asset_attributes import load_paint_mesh,replace_base_color_texture
from app.generation_lock import run_exclusive


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True);parser.add_argument('--weights',type=Path);parser.add_argument('--reuse-delight',type=Path);parser.add_argument('--source-id',default='58e682a2-907f-4925-98d4-373c755b190e');parser.add_argument('--texture-size',type=int,choices=[1024,2048],default=2048);parser.add_argument('--reference-roles',nargs='+',choices=['front','left','back','right'],default=['front']);parser.add_argument('--controls-only',action='store_true');args=parser.parse_args()
    if args.reference_roles[0]!='front' or len(set(args.reference_roles))!=len(args.reference_roles):raise ValueError('Start with front and supply unique reference roles.')
    out=args.output;out.mkdir(parents=True,exist_ok=False)
    source=ROOT/'data/models'/str(uuid.UUID(args.source_id))
    digest=hashlib.sha256((source/'model.glb').read_bytes()).hexdigest();start=time.monotonic()
    report=dict(experimental=True,source=source.name,raster_backend='experimental OpenGL adapter',
        render_size=512,texture_size=args.texture_size,shape_changed=False,uv_changed=False,applied_to_final_model=False,seed=0,
        neural_inference_completed=False,source_sha256=digest,conditioning_views=args.reference_roles,
        multiview_steps=30,offload='component CPU (delight: sequential)',full_visual_acceptance=False,
        reference_sha256=hashlib.sha256((source/'references/front.png').read_bytes()).hexdigest())
    try:
        mesh=load_paint_mesh(source/'model.glb');renderer=make_paint_renderer(default_resolution=512,texture_size=args.texture_size,device='cuda')
        renderer.load_mesh(mesh)
        azims=[0,90,180,270,0,180];elevs=[0,0,0,0,90,-90]
        normals=[renderer.render_normal(e,a,use_abs_coor=True,return_type='pl') for e,a in zip(elevs,azims)]
        positions=[renderer.render_position(e,a,return_type='pl') for e,a in zip(elevs,azims)]
        board=Image.new('RGB',(1536,1024),'white')
        for i,(n,p) in enumerate(zip(normals,positions)):
            n.save(out/f'normal-{i}.png');p.save(out/f'position-{i}.png');board.paste(n.resize((256,256)),(i*256,0));board.paste(p.resize((256,256)),(i*256,256))
        board.crop((0,0,1536,512)).save(out/'controls.jpg',quality=93)
        report['controls_rendered']=True;print('CONTROLS_RENDERED',flush=True)
        if args.controls_only:return
        if args.weights is None:raise ValueError('Supply prepared local weights.')
        from hy3dgen.texgen.pipelines import Hunyuan3DTexGenConfig,Hunyuan3DPaintPipeline
        from hy3dgen.texgen.utils.multiview_utils import Multiview_Diffusion_Net
        from hy3dgen.texgen.utils.dehighlight_utils import Light_Shadow_Remover
        config=Hunyuan3DTexGenConfig(str(args.weights/'hunyuan3d-delight-v2-0'),str(args.weights/'hunyuan3d-paint-v2-0-turbo'),'hunyuan3d-paint-v2-0-turbo');config.device='cpu'
        shell=Hunyuan3DPaintPipeline.__new__(Hunyuan3DPaintPipeline);shell.config=config;shell.render=renderer
        image=shell.recenter_image(Image.open(source/'references/front.png').convert('RGBA'))
        torch.cuda.reset_peak_memory_stats()
        if args.reuse_delight:
            previous=json.loads((args.reuse_delight/'report.json').read_text(encoding='utf-8'))
            if previous['source_sha256']!=digest or previous.get('reference_sha256')!=report['reference_sha256']:
                raise ValueError('Delight source does not match the unchanged model and reference.')
            image=Image.open(args.reuse_delight/'delit-reference.png').copy();report['delight_reused_from']=args.reuse_delight.name
        else:
            print('LOAD_DELIGHT_CPU',flush=True);delight=Light_Shadow_Remover(config)
            delight.pipeline.enable_sequential_cpu_offload();delight.pipeline.enable_vae_slicing();delight.pipeline.set_progress_bar_config(disable=False)
            print('DELIGHT_START',flush=True);image=delight(image);del delight
        image.save(out/'delit-reference.png');report['delight_completed']=True
        prompts=[image]
        if len(args.reference_roles)>1:
            delight=Light_Shadow_Remover(config);delight.pipeline.enable_sequential_cpu_offload();delight.pipeline.enable_vae_slicing()
            for role in args.reference_roles[1:]:
                print('DELIGHT_ADDITIONAL',role,flush=True)
                prompt=delight(shell.recenter_image(Image.open(source/'references'/f'{role}.png').convert('RGBA')))
                prompt.save(out/f'delit-{role}.png');prompts.append(prompt)
            del delight
        report['reference_hashes']={role:hashlib.sha256((source/'references'/f'{role}.png').read_bytes()).hexdigest() for role in args.reference_roles}
        gc.collect();torch.cuda.empty_cache();print('LOAD_MULTIVIEW_CPU',flush=True)
        # The published config names its custom UNet library "modules". Load
        # the vendored class explicitly rather than importing an ambiguous module.
        from hy3dgen.texgen.hunyuanpaint.pipeline import HunyuanPaintPipeline
        from hy3dgen.texgen.hunyuanpaint.unet.modules import UNet2p5DConditionModel
        from diffusers import AutoencoderKL,DDIMScheduler,LCMScheduler
        from transformers import CLIPTextModel,CLIPTokenizer,CLIPImageProcessor
        root=args.weights/'hunyuan3d-paint-v2-0-turbo'
        unet=UNet2p5DConditionModel.from_pretrained(str(root/'unet'),torch_dtype=torch.float16);unet.eval()
        pipe=HunyuanPaintPipeline(vae=AutoencoderKL.from_pretrained(root/'vae',torch_dtype=torch.float16),
            text_encoder=CLIPTextModel.from_pretrained(root/'text_encoder',torch_dtype=torch.float16),
            tokenizer=CLIPTokenizer.from_pretrained(root/'tokenizer'),unet=unet,
            scheduler=DDIMScheduler.from_pretrained(root/'scheduler'),
            feature_extractor=CLIPImageProcessor.from_pretrained(root/'feature_extractor'))
        pipe.scheduler=LCMScheduler.from_config(pipe.scheduler.config,timestep_spacing='trailing');pipe.set_turbo(True)
        model=Multiview_Diffusion_Net.__new__(Multiview_Diffusion_Net);model.device='cpu';model.view_size=512;model.pipeline=pipe
        # Fine-grained offload is incompatible with repeated direct accesses to
        # learned parameters in this custom UNet. Component offload preserves them.
        model.pipeline.enable_model_cpu_offload();model.pipeline.enable_vae_slicing();model.pipeline.enable_vae_tiling()
        model.pipeline.set_progress_bar_config(disable=False)
        camera_info=[(((a//30)+9)%12)//({0:1,90:3,-90:3}[e])+{0:12,90:40,-90:36}[e] for e,a in zip(elevs,azims)]
        print('NEURAL_PAINT_START',flush=True);neural_start=time.monotonic();model.seed_everything(0)
        # Upstream wrapper constructs its generator from pipeline.device, which
        # can be meta under sequential offload. Use the actual execution device.
        views=pipe([prompt.resize((512,512)) for prompt in prompts],num_inference_steps=30,
            generator=torch.Generator(device='cuda').manual_seed(0),width=512,height=512,
            num_in_batch=6,camera_info_gen=[camera_info],camera_info_ref=[list(range(len(prompts)))],
            normal_imgs=[normals],position_imgs=[positions]).images
        report['neural_paint_seconds']=round(time.monotonic()-neural_start,2)
        report['effective_scheduler_updates']=len(pipe.scheduler.timesteps)
        for i,v in enumerate(views):v.save(out/f'generated-{i}.png')
        report['neural_inference_completed']=True
        del model,pipe,unet;gc.collect();torch.cuda.empty_cache()
        texture,mask=shell.bake_from_multiview(views,elevs,azims,[1,.1,.5,.1,.05,.05],method='fast')
        texture=shell.texture_inpaint(texture,(mask.squeeze(-1).cpu().numpy()*255).astype('uint8'))
        # Upstream renderer flips V on ingestion; export through its own getter.
        renderer.set_texture(texture);painted=renderer.save_mesh();image=painted.visual.material.image
        image.save(out/'candidate-texture.png');replace_base_color_texture(source/'model.glb',out/'candidate.glb',image)
        report['candidate_written']=True;report['peak_allocated_mb']=torch.cuda.max_memory_allocated()/1024**2
    except Exception as error:
        report.update(error_type=type(error).__name__,error=str(error));traceback.print_exc()
    finally:
        if torch.cuda.is_initialized():
            report['peak_allocated_mb']=torch.cuda.max_memory_allocated()/1024**2
            report['peak_reserved_mb']=torch.cuda.max_memory_reserved()/1024**2
        report['seconds']=round(time.monotonic()-start,2);report['source_unchanged']=hashlib.sha256((source/'model.glb').read_bytes()).hexdigest()==digest
        (out/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report),flush=True)
    if report.get('error'):raise SystemExit(1)


if __name__=='__main__':run_exclusive(main)
