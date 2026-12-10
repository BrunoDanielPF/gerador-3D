"""Optional geometry engine and explicit transfer of prior estimated colors."""
import gc
import sys
import time
from pathlib import Path

import numpy as np
import trimesh
from scipy.spatial import cKDTree

ROOT=Path(__file__).resolve().parent.parent
HUNYUAN_REVISION='f90a0f7df7d5e6f71109cf333f6a95a0ae3194a6'
HUNYUAN_MV_REVISION='3a761b539b29fe4ff64714813aa9560fd66f5de0'


def generate_hunyuan(image,resolution=256,steps=5,notify=lambda message:None,*,multiview=False,multiview_variant='turbo',shared_scale_extents=None):
    if multiview_variant not in ('turbo','standard') or (not multiview and multiview_variant!='turbo'):
        raise ValueError('Variante de geometria incompatível com o motor selecionado.')
    if shared_scale_extents is not None and not multiview:
        raise ValueError('Common-scale framing requires multiview input.')
    import torch
    from huggingface_hub import hf_hub_download
    sys.path.insert(0,str(ROOT/'vendor'/'Hunyuan3D-2'))
    from hy3dgen.shapegen import Hunyuan3DDiTFlowMatchingPipeline
    from hy3dgen.shapegen.models.autoencoders import VanillaVolumeDecoder
    start=time.monotonic()
    if multiview:
        if not isinstance(image,dict) or not image or set(image)-{'front','left','back','right'}:
            raise ValueError('Use referências identificadas como front, left, back e right.')
        repo='tencent/Hunyuan3D-2mv';revision=HUNYUAN_MV_REVISION
        subfolder='hunyuan3d-dit-v2-mv'+('-turbo' if multiview_variant=='turbo' else '')
        engine='Hunyuan3D-2mv'+(' Turbo' if multiview_variant=='turbo' else ' Standard')
    else:
        repo='tencent/Hunyuan3D-2mini';subfolder='hunyuan3d-dit-v2-mini-turbo';revision=HUNYUAN_REVISION
        engine='Hunyuan3D-2mini Turbo'
    notify(f'Carregando {engine} com offload para a GPU…')
    config=hf_hub_download(repo,subfolder+'/config.yaml',revision=revision)
    weights=hf_hub_download(repo,subfolder+'/model.fp16.safetensors',revision=revision)
    pipe=Hunyuan3DDiTFlowMatchingPipeline.from_single_file(weights,config,device='cpu',dtype=torch.float16,use_safetensors=True)
    # Dense extraction avoids integer-coordinate truncation observed in the
    # upstream hierarchical decoder. Supply the missing components mapping.
    from .geometry_progress import ReportingVolumeDecoder
    pipe.vae.volume_decoder=ReportingVolumeDecoder(VanillaVolumeDecoder(),notify)
    pipe.components={'conditioner':pipe.conditioner,'model':pipe.model,'vae':pipe.vae}
    if shared_scale_extents is not None:
        from .multiview_framing import SharedScaleImageProcessor
        pipe.image_processor=SharedScaleImageProcessor(pipe.image_processor,shared_scale_extents)
    pipe.enable_model_cpu_offload();pipe.device=torch.device('cuda')
    try:
        notify('Gerando e extraindo a geometria Hunyuan na GPU…')
        with torch.inference_mode():
            mesh=pipe(image=image,num_inference_steps=steps,octree_resolution=resolution,num_chunks=6000,
                      generator=torch.Generator(device='cuda').manual_seed(12345),guidance_scale=5.0,output_type='trimesh',enable_pbar=False)[0]
        if mesh is None or len(mesh.faces)<4 or not np.isfinite(mesh.vertices).all():
            raise ValueError('Hunyuan não produziu uma superfície válida.')
        return mesh,{'engine':engine,'shape_steps':steps,'shape_resolution':resolution,
                     'shape_seconds':round(time.monotonic()-start,1),'seed':12345,'weights_revision':revision,
                     'weights_subfolder':subfolder,
                     'conditioning_views':list(image) if multiview else ['single image']}
    finally:
        for hook in getattr(pipe,'_all_hooks',[]):hook.offload()
        from accelerate.hooks import remove_hook_from_module
        for module in pipe.components.values():remove_hook_from_module(module,recurse=True)
        del pipe;gc.collect();torch.cuda.empty_cache()


def clean_fragments(mesh):
    pieces=mesh.split(only_watertight=False)
    minimum=max(40,len(mesh.faces)*.001)
    keep=[piece for piece in pieces if len(piece.faces)>=minimum]
    return trimesh.util.concatenate(keep) if keep else mesh.copy()


def camera_basis(camera):
    back=np.asarray(camera['position'],dtype=float)-np.asarray(camera['target'],dtype=float);back/=np.linalg.norm(back)
    right=np.cross(-back,[0,0,1]);right/=np.linalg.norm(right)
    up=np.cross(back,right)
    return np.stack([right,up,back])


def transfer_prior_colors(mesh,prior,reference):
    from .texturing import fit_reference_camera
    # All callers use common Z-up coordinates here.
    prior_camera,_=fit_reference_camera(prior,reference)
    mesh.visual.vertex_colors=[180,180,180,255]
    camera,matrix=fit_reference_camera(mesh.simplify_quadric_decimation(face_count=8000),reference,color_weight=0)
    prior_basis=camera_basis(prior_camera);target_basis=camera_basis(camera)
    ratio=np.linalg.norm(np.asarray(prior_camera['position'])-prior_camera['target'])/np.linalg.norm(np.asarray(camera['position'])-camera['target'])
    tree=cKDTree(prior.vertices)
    values=np.asarray(prior.visual.vertex_colors[:,:3],dtype=np.float32)/255
    def sample(points):
        view=(points-np.asarray(camera['target']))@target_basis.T
        aligned=view@prior_basis*ratio+np.asarray(prior_camera['target'])
        distance,index=tree.query(aligned,k=4)
        weight=1/np.maximum(distance,1e-5)**2;weight/=weight.sum(axis=1,keepdims=True)
        return (values[index]*weight[:,:,None]).sum(axis=1)
    mesh.visual.vertex_colors=np.uint8(np.clip(sample(mesh.vertices),0,1)*255)
    return mesh,sample,(camera,matrix)
