"""Known-camera research controls; no production camera fitting or shape editing."""
import numpy as np
import trimesh
from PIL import Image
from app.texturing import pose_matrix

ANGLES={'front':0,'front_left':45,'left':90,'back_left':135,'back':180,'back_right':225,'right':270,'front_right':315}
CARDINALS=('front','left','back','right')


def known_cameras(mesh):
    center=mesh.bounds.mean(0);extent=float(mesh.extents.max());radius=float(np.linalg.norm(mesh.vertices-center,axis=1).max())
    # One shared camera orbit, target, elevation and FOV for every view.
    distance=radius/np.sin(np.radians(20))/.82
    result={}
    for role,angle in ANGLES.items():
        az=np.radians(angle);el=np.radians(8)
        eye=center+distance*np.array([np.sin(az)*np.cos(el),np.sin(el),np.cos(az)*np.cos(el)])
        camera=dict(position=eye.tolist(),target=center.tolist(),fov=40,projection_enabled=True)
        result[role]=(camera,pose_matrix(eye,center,(0,1,0),40))
    return result


class PreserveCanvasProcessor:
    """Keep calibrated 512px images intact, including their principal points."""
    return_view_idx=True
    def __init__(self,previous):
        self.size=previous.size;self.view2idx=previous.view2idx
    def __call__(self,image_dict,**kwargs):
        import torch
        from hy3dgen.shapegen.preprocessors import array_to_tensor
        images=[];masks=[];indices=[]
        for role in sorted(image_dict,key=self.view2idx.get):
            image=image_dict[role].convert('RGBA')
            if image.size!=(self.size,self.size):raise ValueError('Exact calibrated canvas required.')
            rgba=np.asarray(image);alpha=rgba[:,:,3:4].astype(float)/255
            rgb=np.uint8(np.rint(rgba[:,:,:3]*alpha+255*(1-alpha)))
            images.append(array_to_tensor(rgb));masks.append(array_to_tensor(rgba[:,:,3:4].copy()));indices.append(self.view2idx[role])
        return dict(image=torch.cat(images,0).unsqueeze(0),mask=torch.cat(masks,0).unsqueeze(0),view_idxs=tuple(indices))


def reconstruct_control(images,framing,notify=print,*,seed=12345):
    if framing == 'eight_interpolated':
        if set(images) != set(ANGLES):
            raise ValueError('Eight named references required.')
    elif set(images)!=set(CARDINALS) or framing not in ('native','preserve_canvas','joint_canvas'):raise ValueError('Named cardinal controls and known framing required.')
    import gc,sys,time,torch
    from pathlib import Path
    from huggingface_hub import hf_hub_download
    from app.geometry import HUNYUAN_MV_REVISION
    from app.geometry_progress import ReportingVolumeDecoder
    root=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(root/'vendor/Hunyuan3D-2'))
    from hy3dgen.shapegen import Hunyuan3DDiTFlowMatchingPipeline
    from hy3dgen.shapegen.models.autoencoders import VanillaVolumeDecoder
    repo='tencent/Hunyuan3D-2mv';sub='hunyuan3d-dit-v2-mv-turbo'
    config=hf_hub_download(repo,sub+'/config.yaml',revision=HUNYUAN_MV_REVISION,local_files_only=True)
    weights=hf_hub_download(repo,sub+'/model.fp16.safetensors',revision=HUNYUAN_MV_REVISION,local_files_only=True)
    started=time.monotonic();torch.cuda.reset_peak_memory_stats()
    pipe=Hunyuan3DDiTFlowMatchingPipeline.from_single_file(weights,config,device='cpu',dtype=torch.float16,use_safetensors=True)
    pipe.vae.volume_decoder=ReportingVolumeDecoder(VanillaVolumeDecoder(),notify)
    pipe.components={'conditioner':pipe.conditioner,'model':pipe.model,'vae':pipe.vae}
    if framing == 'eight_interpolated':
        encoders = [m for m in pipe.conditioner.modules() if hasattr(m, 'view_embed')]
        if len(encoders) != 1 or encoders[0].view_embed.shape[1] != 4:
            raise ValueError('Expected one four-view encoder.')
        encoder = encoders[0]
        base = encoder.view_embed
        midway = (base + base.roll(-1, dims=1)) / 2
        encoder.view_embed = torch.stack((base, midway), dim=2).flatten(1, 2)
        encoder.view_num = 8
        pipe.image_processor.view2idx = {role: angle // 45 for role, angle in ANGLES.items()}
    if framing=='preserve_canvas':pipe.image_processor=PreserveCanvasProcessor(pipe.image_processor)
    elif framing=='joint_canvas':
        from app.joint_canvas import JointCanvasProcessor
        pipe.image_processor=JointCanvasProcessor(pipe.image_processor)
    pipe.enable_model_cpu_offload();pipe.device=torch.device('cuda')
    try:
        with torch.inference_mode():
            mesh=pipe(image=images,num_inference_steps=8,octree_resolution=256,num_chunks=6000,
                generator=torch.Generator(device='cuda').manual_seed(seed),guidance_scale=5.,output_type='trimesh',enable_pbar=False)[0]
        if mesh is None or not np.isfinite(mesh.vertices).all() or len(mesh.faces)<4:raise ValueError('Invalid reconstructed control.')
        return mesh,dict(engine='Hunyuan3D-2mv Turbo',weights_revision=HUNYUAN_MV_REVISION,framing=framing,
            steps=8,resolution=256,seed=seed,seconds=round(time.monotonic()-started,2),
            peak_torch_allocated_mib=round(torch.cuda.max_memory_allocated()/1024**2,2),native_triangles=len(mesh.faces),
            reduction=False,fragment_cleanup=False,coordinate_system='Y-up',conditioning_transform=getattr(pipe.image_processor,'last_transform',None))
    finally:
        for hook in getattr(pipe,'_all_hooks',[]):hook.offload()
        from accelerate.hooks import remove_hook_from_module
        for module in pipe.components.values():remove_hook_from_module(module,recurse=True)
        del pipe;gc.collect();torch.cuda.empty_cache()


def fit_cardinal_frame(mesh,target,cameras,references,*,training_roles=CARDINALS):
    """One bounded similarity frame. Defaults to the original cardinal controls."""
    if tuple(training_roles) not in (CARDINALS, tuple(ANGLES)):
        raise ValueError("Use either cardinal or all eight training views.")
    from scipy.optimize import minimize
    from app.master_benchmark import frame_master
    from app.texturing import SurfaceRenderer
    center=target.bounds.mean(0);extent=float(target.extents.max());candidates=[]
    masks={r:np.asarray(references[r].getchannel('A').resize((128,128),Image.Resampling.NEAREST))>128 for r in training_roles}
    for yaw in (0,90,180,270):
        aligned,initial=frame_master(mesh,target.bounds,yaw)
        proxy=aligned.simplify_quadric_decimation(face_count=8000) if len(aligned.faces)>8000 else aligned.copy()
        vertices=proxy.vertices.copy();normals=proxy.vertex_normals.copy();renderer=SurfaceRenderer(proxy,clay=True)
        def transform(p):
            matrix=np.eye(4);matrix[:3,:3]*=p[3];matrix[:3,3]=center*(1-p[3])+p[:3];return matrix
        def objective(p):
            moved=trimesh.transform_points(vertices,transform(p))
            with renderer.ctx:renderer.buffer.write(np.c_[moved,normals].astype('f4').tobytes())
            losses=[]
            for role in training_roles:
                alpha=renderer.render(cameras[role][1],128)[:,:,3]>.5;mask=masks[role]
                losses.append(1-float((alpha&mask).sum()/max(1,(alpha|mask).sum())))
            return float(np.mean(losses)+.0001*np.sum(np.r_[p[:3]/extent,p[3]-1]**2))
        try:
            zero=np.array([0.,0.,0.,1.]);loss=objective(zero)
            fit=minimize(objective,zero,method='Powell',bounds=[(-extent*.15,extent*.15)]*3+[(.8,1.2)],
                options=dict(maxfev=600,maxiter=15,xtol=.0005,ftol=.0001))
            parameters=fit.x if fit.fun<loss else zero
            score=min(float(fit.fun),loss)
        finally:renderer.close()
        matrix=transform(parameters)@initial
        candidates.append(dict(yaw=yaw,loss=score,matrix=matrix.tolist(),optimizer_success=bool(fit.success)))
    chosen=min(candidates,key=lambda c:c['loss']);output=mesh.copy();output.apply_transform(chosen['matrix'])
    return output,dict(chosen=chosen,candidates=candidates,training_roles=list(training_roles),reserved_used=False,
        limitation='Known source bounds provide scale/center; discrete yaw chosen by training silhouettes, not semantic confirmation.')
