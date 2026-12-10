"""Isolated Hunyuan shape experiment; retains logs, actual mesh and hardware stats."""
import argparse
import json
import sys
import time
import traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'vendor'/'Hunyuan3D-2'))

parser=argparse.ArgumentParser()
parser.add_argument('reference',type=Path);parser.add_argument('output',type=Path)
parser.add_argument('--steps',type=int,default=5);parser.add_argument('--resolution',type=int,default=256)
args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=True)
run_started=time.monotonic()
def failure(kind,error,trace):
    record={'engine':'Hunyuan3D-2mini Turbo','status':'failed','error':str(error),'seconds':round(time.monotonic()-run_started,1)}
    if 'torch' in globals() and torch.cuda.is_available():record['peak_vram_mb']=round(torch.cuda.max_memory_allocated()/1024**2)
    (args.output/'failure.json').write_text(json.dumps(record,indent=2),encoding='utf-8')
    traceback.print_exception(kind,error,trace)
sys.excepthook=failure
print('Inicializando experimento Hunyuan3D-2mini Turbo',flush=True)
import numpy as np
import torch
from PIL import Image
from huggingface_hub import hf_hub_download
from hy3dgen.shapegen import Hunyuan3DDiTFlowMatchingPipeline
from hy3dgen.shapegen.models.autoencoders import VanillaVolumeDecoder
start=time.monotonic()
subfolder='hunyuan3d-dit-v2-mini-turbo'
revision='f90a0f7df7d5e6f71109cf333f6a95a0ae3194a6'
config=hf_hub_download('tencent/Hunyuan3D-2mini',subfolder+'/config.yaml',revision=revision)
weights=hf_hub_download('tencent/Hunyuan3D-2mini',subfolder+'/model.fp16.safetensors',revision=revision)
print('Carregando pesos em CPU e configurando offload para CUDA',flush=True)
pipe=Hunyuan3DDiTFlowMatchingPipeline.from_single_file(weights,config,device='cpu',dtype=torch.float16,use_safetensors=True)
pipe.vae.volume_decoder=VanillaVolumeDecoder()
# The upstream helper expects Diffusers-style components but this pipeline is a
# plain Python class. Supply that mapping without changing third-party sources.
pipe.components={'conditioner':pipe.conditioner,'model':pipe.model,'vae':pipe.vae}
pipe.enable_model_cpu_offload()
pipe.device=torch.device('cuda')
image=Image.open(args.reference).convert('RGBA')
print('Gerando geometria na GPU',flush=True)
with torch.inference_mode():
    mesh=pipe(image=image,num_inference_steps=args.steps,octree_resolution=args.resolution,num_chunks=6000,
              generator=torch.Generator(device='cuda').manual_seed(12345),guidance_scale=5.0,output_type='trimesh')[0]
if mesh is None or len(mesh.faces)<4 or not np.isfinite(mesh.vertices).all():
    raise RuntimeError('Reconstrução Hunyuan inválida.')
mesh.fix_normals();mesh.export(args.output/'hunyuan-raw.glb')
np.savez_compressed(args.output/'reconstruction.npz',vertices=mesh.vertices,faces=mesh.faces)
stats={'engine':'Hunyuan3D-2mini Turbo','steps':args.steps,'resolution':args.resolution,'seed':12345,
       'status':'completed','volume_decoder':'dense',
       'seconds':round(time.monotonic()-start,1),'triangles':len(mesh.faces),'vertices':len(mesh.vertices),
       'peak_vram_mb':round(torch.cuda.max_memory_allocated()/1024**2),'gpu':torch.cuda.get_device_name(0),
       'source_commit':'f8db63096c8282cb27354314d896feba5ba6ff8a','weights_revision':revision,'textured':False}
(args.output/'benchmark.json').write_text(json.dumps(stats,indent=2),encoding='utf-8')
print(json.dumps(stats,indent=2),flush=True)
