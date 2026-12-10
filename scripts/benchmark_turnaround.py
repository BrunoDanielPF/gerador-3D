"""Same multiview model/seed/settings, one or four supplied reference views."""
import argparse,json,sys,time,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np
import torch
from PIL import Image
from app.geometry import generate_hunyuan,clean_fragments

p=argparse.ArgumentParser();p.add_argument('references',type=Path);p.add_argument('--output',type=Path,required=True)
p.add_argument('--front-only',action='store_true');p.add_argument('--resolution',type=int,default=256);p.add_argument('--steps',type=int,default=8);args=p.parse_args()
args.output.mkdir(parents=True,exist_ok=True)
roles=['front'] if args.front_only else ['front','left','back','right']
images={role:Image.open(args.references/f'{role}.png').convert('RGBA') for role in roles}
started=time.perf_counter();report={'views':roles,'held_out':['front_left','back_left','back_right','front_right']}
try:
    torch.cuda.reset_peak_memory_stats()
    mesh,stats=generate_hunyuan(images,resolution=args.resolution,steps=args.steps,multiview=True,notify=lambda s:print(s,flush=True))
    mesh=clean_fragments(mesh);mesh.visual.vertex_colors=[192,142,84,255]
    np.savez_compressed(args.output/'reconstruction.npz',vertices=mesh.vertices,faces=mesh.faces)
    mesh.export(args.output/'geometry-high.glb');low=mesh.simplify_quadric_decimation(face_count=8000);low.visual.vertex_colors=[192,142,84,255];low.export(args.output/'geometry-8k.glb')
    report.update(status='complete',**stats,source_faces=len(mesh.faces),reduced_faces=len(low.faces),
                  peak_cuda_mb=torch.cuda.max_memory_allocated()/1024**2)
except Exception as error:
    report.update(status='failed',error=str(error),traceback=traceback.format_exc());traceback.print_exc()
finally:
    report['seconds']=time.perf_counter()-started
    (args.output/'benchmark.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report,indent=2),flush=True)
sys.exit(0 if report['status']=='complete' else 1)
