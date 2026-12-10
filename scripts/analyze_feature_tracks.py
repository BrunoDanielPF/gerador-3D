"""Re-run the three-view diagnostic on cached geometry without neural inference."""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np
import trimesh
from PIL import Image
from app.mesh import godot_transform
from app.texturing import pose_matrix
from app.head_projection import HeadRegion
from app.region_masks import load_region_masks
from app.surface_anchors import analyze_head_correspondences

def analyze(job,output):
    folder=ROOT/'data/models'/job;meta=json.loads((folder/'metadata.json').read_text(encoding='utf-8'));parts=json.loads((folder/'parts.json').read_text())
    data=np.load(folder/'reconstruction.npz');source=trimesh.Trimesh(data['vertices'],data['faces'],process=False);source.visual.vertex_colors=[180,130,65,255]
    mesh=source.simplify_quadric_decimation(face_count=8000);inverse=np.linalg.inv(godot_transform(source,meta['size_m']));views={}
    for role,camera in meta['reference_cameras'].items():
        camera=camera.copy()
        for key in ('position','target'):camera[key]=trimesh.transform_points([camera[key]],inverse)[0].tolist()
        views[role]=(Image.open(folder/meta['reference_images'][role]).convert('RGBA'),camera,pose_matrix(camera['position'],camera['target'],fov=camera['fov']))
    region=HeadRegion(views,parts['detections']);patches={}
    for role,patch in meta['head_alignment']['patches'].items():
        camera=patch['camera'];image=Image.open(folder/'diagnostics'/f'head-reference-{role}.png').convert('RGBA')
        patches[role]=(image,camera,pose_matrix(camera['position'],camera['target'],fov=camera['fov']))
    masks=load_region_masks(folder/'diagnostics/regions')
    return analyze_head_correspondences(mesh,views,region,patches,parts,meta['head_alignment'],output,region_masks=masks,references=folder/'references')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('job');p.add_argument('--output',type=Path,required=True);args=p.parse_args()
    report=analyze(args.job,args.output)
    joint=report.get('joint_calibration',{})
    print(json.dumps(dict(accepted=report['accepted'],tracks={r:dict(classification=t['classification'],heldout=t.get('leave_one_view_out')) for r,t in report['third_view_analysis']['tracks'].items()},
        joint_calibration=dict(accepted=joint.get('accepted',False),folds={name:dict(accepted=fold['accepted'],before_pixels=fold.get('validation_before',{}).get('mean_pixels'),
            after_pixels=fold.get('validation_after',{}).get('mean_pixels'),gates=fold.get('gates')) for name,fold in joint.get('folds',{}).items()})),indent=2),flush=True)
