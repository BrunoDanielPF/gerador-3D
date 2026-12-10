"""Measure source hat bands and validate a 3D strip without editing geometry."""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np,trimesh
from PIL import Image,ImageDraw
from app.hat_band import extract_band,cross_validate_strip,strip_distance
from app.texturing import SurfaceRenderer,pose_matrix
p=argparse.ArgumentParser();p.add_argument('job');p.add_argument('--hat-masks',type=Path,required=True);p.add_argument('--output',type=Path,required=True);args=p.parse_args();folder=ROOT/'data/models'/args.job;out=args.output;out.mkdir(parents=True,exist_ok=True)
meta=json.loads((folder/'metadata.json').read_text(encoding='utf-8'));images={r:Image.open(folder/f'reference-{r}.png').convert('RGBA') for r in meta['reference_cameras']};hats={r:np.asarray(Image.open(args.hat_masks/f'hat-{r}.png'))>128 for r in images}
bands,report=extract_band(images,hats,out);print('BAND',report['accepted'],report.get('cluster'),report.get('views'),flush=True)
if bands is None:sys.exit(0)
mesh=trimesh.load(folder/'model.glb',force='mesh');renderer=SurfaceRenderer(mesh);observations={};depths={}
try:
 for role,cam in meta['reference_cameras'].items():
  depth=renderer.render(pose_matrix(cam['position'],cam['target'],(0,1,0),cam['fov']),512,positions=True);valid=hats[role]&(depth[:,:,3]>.5);depths[role]=depth
  observations[role]={'points':depth[valid,:3],'band':bands[role][valid]}
finally:renderer.close()
parameters,fit=cross_validate_strip(observations);(out/'strip-fit.json').write_text(json.dumps(fit,indent=2),encoding='utf-8');np.savez_compressed(out/'observations.npz',**{r+'_points':o['points'] for r,o in observations.items()},**{r+'_band':o['band'] for r,o in observations.items()})
canvas=Image.new('RGB',(2048,552),'#151923');draw=ImageDraw.Draw(canvas)
for i,(role,image) in enumerate(images.items()):
 tile=np.asarray(image.convert('RGB')).copy();depth=depths[role];pred=(np.abs(strip_distance(depth[:,:,:3].reshape(-1,3),fit['all_view_parameters']))<=fit['all_view_parameters'][3]).reshape(512,512)&hats[role]&(depth[:,:,3]>.5)
 source=bands[role];tile[source]=np.uint8(tile[source]*.4+np.array([30,220,240])*.6);tile[pred]=np.uint8(tile[pred]*.4+np.array([245,70,180])*.6)
 canvas.paste(Image.fromarray(tile),(i*512,40));draw.text((i*512+12,12),role+' | cyan source, magenta predicted',fill='white')
canvas.save(out/'band-fit.png');print('FIT',json.dumps(fit,indent=2),flush=True)
