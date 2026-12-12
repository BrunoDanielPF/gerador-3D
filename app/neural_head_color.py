"""Query TripoSR's cached color field without extracting or altering geometry."""
import gc,sys,types,time
import numpy as np
import trimesh
from PIL import Image
from .reconstruction_engines import ROOT,TRIPO_REVISION


def field_coordinates(vertices_y_up):
    vertices=np.asarray(vertices_y_up,float)
    if vertices.ndim!=2 or vertices.shape[1]!=3 or not np.isfinite(vertices).all():raise ValueError('Finite Y-up native vertices required.')
    # Inverse of the extraction adapter's -90 degree rotation about X.
    return vertices@np.array([[1,0,0],[0,0,1],[0,-1,0]],float)


def colored_copy(mesh,colors):
    colors=np.asarray(colors,float)
    if colors.shape!=(len(mesh.vertices),3) or not np.isfinite(colors).all() or colors.min()<0 or colors.max()>1:raise ValueError('One finite RGB color in [0,1] per vertex required.')
    output=mesh.copy();output.visual=trimesh.visual.ColorVisuals(mesh=output,vertex_colors=np.c_[np.rint(colors*255).astype('uint8'),np.full(len(colors),255,dtype='uint8')])
    if not np.array_equal(output.vertices,mesh.vertices) or not np.array_equal(output.faces,mesh.faces):raise ValueError('Painting changed geometry.')
    return output


def query_colors(image,native_vertices,notify=lambda s:None):
    import torch
    from huggingface_hub import hf_hub_download
    from omegaconf import OmegaConf
    if image.mode!='RGBA':raise ValueError('Original prepared RGBA conditioning required.')
    coordinates=field_coordinates(native_vertices);sys.path.insert(0,str(ROOT/'vendor/TripoSR'))
    shim=types.ModuleType('torchmcubes')
    def forbidden(*args,**kwargs):raise RuntimeError('Geometry extraction forbidden in appearance-only audit.')
    shim.marching_cubes=forbidden;previous=sys.modules.get('torchmcubes');sys.modules['torchmcubes']=shim;model=scene=None;started=time.monotonic()
    try:
        from tsr.system import TSR
        config=hf_hub_download('stabilityai/TripoSR','config.yaml',revision=TRIPO_REVISION,local_files_only=True);weights=hf_hub_download('stabilityai/TripoSR','model.ckpt',revision=TRIPO_REVISION,local_files_only=True)
        cfg=OmegaConf.load(config);OmegaConf.resolve(cfg);model=TSR(cfg);model.load_state_dict(torch.load(weights,map_location='cpu',weights_only=True));model.eval().to('cuda');model.renderer.set_chunk_size(4096)
        for block in model.backbone.transformer_blocks:block.set_chunk_feed_forward(512,dim=1)
        rgb=Image.new('RGB',image.size,(128,128,128));rgb.paste(image,mask=image.getchannel('A'))
        torch.manual_seed(12345);torch.cuda.manual_seed_all(12345)
        with torch.inference_mode(),torch.autocast('cuda',dtype=torch.float16):scene=model([rgb],device='cuda')
        for module in (model.image_tokenizer,model.backbone,model.tokenizer,model.post_processor):module.to('cpu')
        torch.cuda.empty_cache();notify('Querying learned color field on existing vertices; no geometry extraction.')
        with torch.inference_mode():colors=model.renderer.query_triplane(model.decoder,torch.as_tensor(coordinates,dtype=torch.float32,device='cuda'),scene[0].float())['color'].float().cpu().numpy()
        return colors,dict(weights_revision=TRIPO_REVISION,seconds=round(time.monotonic()-started,2),geometry_extraction=False,geometry_changed=False,unseen_appearance='Inferred, not observed or independently validated.')
    finally:
        del model,scene;gc.collect();torch.cuda.empty_cache()
        if previous is None:sys.modules.pop('torchmcubes',None)
        else:sys.modules['torchmcubes']=previous
