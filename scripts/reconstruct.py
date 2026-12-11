"""Isolated GPU worker: single image -> TripoSR -> colored GLB with optional game optimization."""
import argparse
import json
import sys
import time
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(ROOT/"vendor"/"TripoSR"))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--job",required=True)
    args=parser.parse_args()
    folder=Path(args.job).resolve()
    settings=json.loads((folder/"request.json").read_text(encoding="utf-8"))
    from app.process_preview import ProcessJournal
    stages=[('setup','Inicialização'),('references','Referência'),('geometry','Volume 3D'),
            ('alignment','Alinhamento'),('texture','Texturas'),('export','Exportação')]
    journal=ProcessJournal(folder,stages=stages)
    def progress(value,message):
        stage=('setup' if value==1 else 'references' if value==5 else 'geometry' if value<=55
               else 'alignment' if value<=65 else 'texture' if value<80 else 'export')
        artifact=None
        if value==15:
            artifact=dict(file='reference.png',label='Referência preparada',kind='image',description='Imagem recortada usada na reconstrução.')
            journal.publish(6,'Imagem de referência preparada.','references',artifact)
            artifact=None
        if value==100:
            artifact=dict(file='model.glb',label='Modelo final',kind='model',description='Malha principal exportada para o Godot.')
        journal.publish(value,message,stage,artifact)
    progress(1,"Inicializando dependências locais de reconstrução…")
    import numpy as np
    import torch
    import trimesh
    from PIL import Image
    from skimage.measure import marching_cubes
    from app.mesh import export_asset, package_asset
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA indisponível. Instale o PyTorch NVIDIA pelo instalar.ps1.")
    # CPU marching cubes avoids compiling a CUDA extension on Windows.
    # Neural inference and density/color evaluation still run on the GPU.
    shim=types.ModuleType("torchmcubes")
    def cpu_marching(volume,level):
        vertices,faces,_,_=marching_cubes(volume.detach().float().cpu().numpy(),level=level)
        return torch.from_numpy(vertices[:,::-1].copy()), torch.from_numpy(faces.astype(np.int64).copy())
    shim.marching_cubes=cpu_marching
    sys.modules["torchmcubes"]=shim
    from tsr.system import TSR
    from huggingface_hub import hf_hub_download
    from omegaconf import OmegaConf
    start=time.monotonic()
    progress(5,"Preparando imagem e separando o fundo…")
    image=Image.open(folder/"source.png").convert("RGBA")
    image.thumbnail((1024,1024))
    if settings["remove_bg"] and image.getchannel("A").getextrema()[0] == 255:
        import rembg
        session=rembg.new_session("u2net",providers=["CPUExecutionProvider"])
        image=rembg.remove(image,session=session)
    bbox=image.getbbox()
    if not bbox:
        raise ValueError("A remoção de fundo deixou a imagem vazia.")
    cut=image.crop(bbox)
    edge=round(max(cut.size)/0.85)
    rgba=Image.new("RGBA",(edge,edge))
    rgba.alpha_composite(cut,((edge-cut.width)//2,(edge-cut.height)//2))
    rgba.save(folder/"reference.png")
    rgb=Image.new("RGB",rgba.size,(128,128,128))
    rgb.paste(rgba,mask=rgba.getchannel("A"))
    progress(15,"Carregando TripoSR local (o primeiro uso baixa os pesos)…")
    revision='5b521936b01fbe1890f6f9baed0254ab6351c04a'
    config=hf_hub_download("stabilityai/TripoSR","config.yaml",revision=revision)
    weights=hf_hub_download("stabilityai/TripoSR","model.ckpt",revision=revision)
    # weights_only avoids executing arbitrary pickle objects in model checkpoints.
    cfg=OmegaConf.load(config)
    OmegaConf.resolve(cfg)
    model=TSR(cfg)
    model.load_state_dict(torch.load(weights,map_location="cpu",weights_only=True))
    model.eval().to("cuda")
    model.renderer.set_chunk_size(4096)
    for block in model.backbone.transformer_blocks:
        block.set_chunk_feed_forward(512,dim=1)
    progress(30,"Interpretando a imagem e reconstruindo o volume na GPU…")
    with torch.inference_mode(),torch.autocast("cuda",dtype=torch.float16):
        scene=model([rgb],device="cuda")
    # Release the large image transformer before extracting the density field.
    model.image_tokenizer.to("cpu")
    model.backbone.to("cpu")
    model.tokenizer.to("cpu")
    model.post_processor.to("cpu")
    torch.cuda.empty_cache()
    progress(50,"Extraindo a superfície 3D e suas cores…")
    with torch.inference_mode():
        meshes=model.extract_mesh(scene.float(),has_vertex_color=True,resolution=settings["resolution"])
    mesh=meshes[0]
    if len(mesh.faces)<4 or not np.isfinite(mesh.vertices).all():
        raise ValueError("O modelo não reconstruiu uma superfície válida. Tente um recorte mais próximo do objeto.")
    mesh.fix_normals()
    geometry_stats={'engine':'TripoSR','weights_revision':revision}
    color_sampler=None;calibration=None
    if settings.get('engine','triposr')=='hunyuan-mini':
        from app.geometry import generate_hunyuan,clean_fragments,transfer_prior_colors
        np.savez_compressed(folder/'color-prior.npz',vertices=mesh.vertices,faces=mesh.faces,colors=mesh.visual.vertex_colors)
        prior=mesh
        mesh,geometry_stats=generate_hunyuan(rgba,settings['resolution'],notify=lambda message:progress(55,message))
        mesh.apply_transform(trimesh.transformations.rotation_matrix(np.pi/2,[1,0,0]))
        mesh=clean_fragments(mesh);mesh.fix_normals()
        progress(62,'Alinhando cores estimadas e preparando a projeção da referência…')
        mesh,color_sampler,calibration=transfer_prior_colors(mesh,prior,rgba)
    np.savez_compressed(folder/'reconstruction.npz',vertices=mesh.vertices,faces=mesh.faces,colors=mesh.visual.vertex_colors)
    appearance=None
    if settings.get('appearance','vertex')=='texture':
        from app.texturing import TextureBaker
        progress(65,"Alinhando a vista da referência para preservar os detalhes…")
        def colors_at(points):
            if color_sampler is not None:return color_sampler(points)
            with torch.inference_mode():
                query=model.renderer.query_triplane(model.decoder,torch.as_tensor(points,dtype=torch.float32,device='cuda'),scene[0].float())
            return query['color'].float().cpu().numpy()
        appearance=TextureBaker(mesh,rgba,colors_at,settings.get('texture_resolution',1024),settings.get('projection_strength',.95),calibration=calibration)
        progress(75,"Criando texturas UV e projetando apenas superfícies visíveis…")
    progress(80,"Preparando geometria, pintura e exportação para Godot…")
    metadata=export_asset(mesh,folder,settings["triangles"],settings["size_m"],settings["flat"],settings,appearance=appearance)
    metadata["generation_seconds"]=round(time.monotonic()-start,1)
    metadata["gpu"]=torch.cuda.get_device_name(0)
    metadata['weights_revision']=revision
    metadata['geometry_engine']=geometry_stats
    if settings.get('engine')=='hunyuan-mini':
        metadata['generator']='Hunyuan3D-2mini Turbo geometry + TripoSR prior colors + visible reference projection'
    metadata["peak_vram_mb"]=round(torch.cuda.max_memory_allocated()/1024**2)
    (folder/"metadata.json").write_text(json.dumps(metadata,indent=2,ensure_ascii=False),encoding="utf-8")
    # Refresh archive metadata after adding measured generation information.
    package_asset(folder)
    progress(100,"Modelo 3D pronto para revisar e importar no Godot.")


if __name__=="__main__":
    from app.generation_lock import run_exclusive
    run_exclusive(main)
