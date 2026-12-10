"""Prepare reproducible portable paint guides from an exported Godot GLB."""
import argparse,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
import trimesh
from app.paint_controls import prepare_paint_mesh,render_controls
p=argparse.ArgumentParser();p.add_argument('job',type=Path);p.add_argument('--output',type=Path,required=True);p.add_argument('--six-views',action='store_true');args=p.parse_args()
args.output.mkdir(parents=True,exist_ok=True)
mesh=next(iter(trimesh.load(args.job/'model.glb',force='scene').geometry.values()))
mesh,transform=prepare_paint_mesh(mesh);views=render_controls(mesh,include_poles=args.six_views)
mesh.export(args.output/'control-mesh.glb');records=[]
for view in views:
    for kind in ('normal','position'):view[kind].save(args.output/f'{kind}-{view["tag"]}.png')
    records.append({k:view[k] for k in ('azimuth','elevation','tag','camera_id','matrix','eye')})
(args.output/'cameras.json').write_text(json.dumps({'transform':transform,'views':records,'image_y':'framebuffer'},indent=2))
print('Prepared four upright guides:',args.output)
