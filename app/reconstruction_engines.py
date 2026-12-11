"""Research adapters returning native dense geometry in a common Y-up frame.

No painting, fragment filtering or game reduction occurs in these adapters.
The production engine selection is unchanged.
"""
from dataclasses import dataclass
from pathlib import Path
import gc,sys,time,types
import numpy as np
import trimesh
from PIL import Image

ROOT=Path(__file__).resolve().parent.parent
TRIPO_REVISION='5b521936b01fbe1890f6f9baed0254ab6351c04a'


@dataclass(frozen=True)
class MasterConfig:
    engine: str
    resolution: int=256
    seed: int=12345

    def __post_init__(self):
        if self.engine not in ('triposr-single','hunyuan-mini-single'):raise ValueError('Unknown research engine.')
        if self.resolution not in (96,128,192,256):raise ValueError('Unsupported extraction resolution.')
        if self.seed!=12345:raise ValueError('This controlled first round uses seed 12345 only.')


def prepare_single_reference(image,size=512,border=.15):
    if not isinstance(image,Image.Image) or not 64<=size<=1024 or not 0<border<.5:raise ValueError('Valid image framing required.')
    image=image.convert('RGBA');box=image.getchannel('A').point(lambda x:255 if x>=16 else 0).getbbox()
    if box is None:raise ValueError('Empty reference.')
    crop=image.crop(box);edge=max(1,round(max(crop.size)/(1-border)));canvas=Image.new('RGBA',(edge,edge),(255,255,255,0))
    canvas.alpha_composite(crop,((edge-crop.width)//2,(edge-crop.height)//2))
    return canvas.resize((size,size),Image.Resampling.LANCZOS)


def validate_master(mesh):
    if not isinstance(mesh,trimesh.Trimesh) or len(mesh.faces)<4 or not np.isfinite(mesh.vertices).all():raise ValueError('Engine returned invalid geometry.')
    if not np.isfinite(mesh.extents).all() or mesh.extents.max()<1e-6:raise ValueError('Degenerate engine volume.')
    return mesh


def _triposr(image,resolution,notify):
    import torch
    from skimage.measure import marching_cubes
    from huggingface_hub import hf_hub_download
    from omegaconf import OmegaConf
    sys.path.insert(0,str(ROOT/'vendor/TripoSR'))
    # Reuse the Windows CPU extraction bridge from the production worker.
    shim=types.ModuleType('torchmcubes')
    def cpu_marching(volume,level):
        vertices,faces,_,_=marching_cubes(volume.detach().float().cpu().numpy(),level=level)
        return torch.from_numpy(vertices[:,::-1].copy()),torch.from_numpy(faces.astype(np.int64).copy())
    shim.marching_cubes=cpu_marching;previous=sys.modules.get('torchmcubes');sys.modules['torchmcubes']=shim
    model=scene=None
    try:
        from tsr.system import TSR
        config=hf_hub_download('stabilityai/TripoSR','config.yaml',revision=TRIPO_REVISION,local_files_only=True)
        weights=hf_hub_download('stabilityai/TripoSR','model.ckpt',revision=TRIPO_REVISION,local_files_only=True)
        cfg=OmegaConf.load(config);OmegaConf.resolve(cfg);notify('Loading cached TripoSR weights.')
        model=TSR(cfg);model.load_state_dict(torch.load(weights,map_location='cpu',weights_only=True));model.eval().to('cuda');model.renderer.set_chunk_size(4096)
        for block in model.backbone.transformer_blocks:block.set_chunk_feed_forward(512,dim=1)
        rgb=Image.new('RGB',image.size,(128,128,128));rgb.paste(image,mask=image.getchannel('A'))
        with torch.inference_mode(),torch.autocast('cuda',dtype=torch.float16):scene=model([rgb],device='cuda')
        for module in (model.image_tokenizer,model.backbone,model.tokenizer,model.post_processor):module.to('cpu')
        torch.cuda.empty_cache();notify('Extracting native TripoSR surface; no cleanup or decimation.')
        with torch.inference_mode():mesh=model.extract_mesh(scene.float(),has_vertex_color=False,resolution=resolution)[0]
        mesh.apply_transform(trimesh.transformations.rotation_matrix(-np.pi/2,[1,0,0]))
        return mesh,dict(engine='TripoSR',weights_revision=TRIPO_REVISION,native_up='Z',background='gray 128',extraction='CPU marching cubes; density/color evaluation on CUDA',density_threshold=25.,steps=None)
    finally:
        del model,scene;gc.collect();torch.cuda.empty_cache()
        if previous is None:sys.modules.pop('torchmcubes',None)
        else:sys.modules['torchmcubes']=previous


def reconstruct_master(images,config,notify=lambda s:None):
    if set(images)!={'front'} or not isinstance(images['front'],Image.Image):raise ValueError('Exactly one named frontal image required for this experiment.')
    import torch
    if not torch.cuda.is_available():raise RuntimeError('CUDA unavailable.')
    torch.manual_seed(config.seed);torch.cuda.manual_seed_all(config.seed);torch.cuda.reset_peak_memory_stats();started=time.monotonic()
    if config.engine=='triposr-single':mesh,stats=_triposr(images['front'],config.resolution,notify)
    else:
        from app.geometry import generate_hunyuan
        mesh,stats=generate_hunyuan(images['front'],config.resolution,5,notify=notify)
        stats.update(native_up='Y',background='native Hunyuan processor',steps=5)
    validate_master(mesh)
    stats.update(adapter=config.engine,resolution=config.resolution,seed=config.seed,seconds=round(time.monotonic()-started,2),peak_torch_allocated_mb=round(torch.cuda.max_memory_allocated()/1024**2,2),
        coordinate_system='Y-up',conditioning_roles=['front'],native_triangles=len(mesh.faces),fragment_cleanup=False,polygon_reduction=False,textured=False,
        limitation='Same frontal image information; native encoder/background processing differs. Native output may already include engine-internal processing; yaw is not assumed semantically confirmed.')
    return mesh,stats
