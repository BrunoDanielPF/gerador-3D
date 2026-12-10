"""Compare fixed-camera silhouettes to observed reference alpha, without refitting."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import numpy as np
import trimesh
from PIL import Image
from app.mesh import godot_transform
from app.texturing import SurfaceRenderer, pose_matrix,fit_reference_camera
from app.turnaround import CANONICAL_AZIMUTHS


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('control',type=Path)
    parser.add_argument('candidates',type=Path,nargs='+')
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--refit',action='store_true',help='Diagnostic camera recalibration; never changes the saved mesh or production cameras.')
    args=parser.parse_args()
    meta=json.loads((args.control/'metadata.json').read_text(encoding='utf-8'))
    settings=json.loads((args.control/'request.json').read_text(encoding='utf-8'))
    with np.load(args.control/'reconstruction.npz') as data:
        control=trimesh.Trimesh(data['vertices'],data['faces'],process=False)
    transform=godot_transform(control,settings['size_m'])
    resolution=512
    references={role:np.asarray(Image.open(args.control/'references'/f'{role}.png').convert('RGBA').resize((resolution,resolution),Image.Resampling.LANCZOS))[:,:,3]>127 for role in ('front','left','back','right')}
    result=dict(control=args.control.name,resolution=resolution,fixed_cameras=True,refit_diagnostic=args.refit,models=[],
                limitation='Contour agreement only: does not assess internal detail, depth, paint or hidden surfaces. Cameras were fitted to the original control; candidates are not refitted.')
    if args.refit:result['limitation']='Contour agreement only. Fixed-camera scores favor the original control. Refit scores are diagnostic: independent view recalibration can mask inconsistent references. No production camera or geometry is changed.'
    for folder in (args.control,*args.candidates):
        with np.load(folder/'reconstruction.npz') as data:
            mesh=trimesh.Trimesh(data['vertices'],data['faces'],process=False)
        coarse=None
        if args.refit:
            coarse=mesh.simplify_quadric_decimation(face_count=8000) if len(mesh.faces)>8000 else mesh.copy()
            coarse.visual.vertex_colors=[180,180,180,255]
        mesh.apply_transform(transform)
        path=folder/('metadata.json' if (folder/'metadata.json').exists() else 'benchmark.json')
        engine=json.loads(path.read_text(encoding='utf-8'))
        engine=engine.get('geometry_engine',engine)
        record=dict(source=folder.name,engine=engine['engine'],steps=engine['shape_steps'],resolution=engine['shape_resolution'],triangles=len(mesh.faces),views={})
        renderer=SurfaceRenderer(mesh,clay=True)
        try:
            for role,observed in references.items():
                camera=meta['reference_cameras'][role]
                matrix=pose_matrix(camera['position'],camera['target'],(0,1,0),camera['fov'])
                predicted=renderer.render(matrix,resolution)[:,:,3]>.5
                intersection=int((observed&predicted).sum())
                union=int((observed|predicted).sum())
                record['views'][role]=dict(iou=intersection/max(1,union),observed_pixels=int(observed.sum()),predicted_pixels=int(predicted.sum()))
                if args.refit:
                    image=Image.open(args.control/'references'/f'{role}.png').convert('RGBA')
                    fitted,fitted_matrix=fit_reference_camera(coarse,image,color_weight=0,azimuth_hint=CANONICAL_AZIMUTHS[role])
                    refitted=renderer.render(fitted_matrix@np.linalg.inv(transform),resolution)[:,:,3]>.5
                    record['views'][role].update(refit_iou=float((observed&refitted).sum()/max(1,(observed|refitted).sum())),
                        diagnostic_camera_z_up=fitted,
                        target_shift_m=float(np.linalg.norm(trimesh.transform_points([fitted['target']],transform)[0]-camera['target'])))
        finally:
            renderer.close()
        record['mean_iou']=float(np.mean([view['iou'] for view in record['views'].values()]))
        if args.refit:record['mean_refit_iou']=float(np.mean([view['refit_iou'] for view in record['views'].values()]))
        result['models'].append(record)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    main()
