"""Known-camera validation and original-image diagnostic of shared camera families."""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np,trimesh
from PIL import Image
from app.shared_orbit import orbit_views,fit_shared_orbit
from app.sheet_geometry import cell_to_prepared,restore_cell_frames,transform_camera,map_pixels
from app.head_projection import project_pixels
from app.surface_anchors import fit_free_feature
from app.stage_quality import silhouette_metrics
from app.texturing import SurfaceRenderer
from scripts.benchmark_stage_quality import CASES,ROLES,RESERVED,board,rgba_image
from app.coherent_control import CARDINALS
from scripts.experiment_projective_bands import sha,save


def emulate_preparation(images):
    prepared={};records=[];affines={}
    for i,role in enumerate(ROLES):
        box=images[role].getchannel('A').getbbox()
        if box is None:raise ValueError('Empty known control.')
        crop=images[role].crop(box);crop.thumbnail((435,435),Image.Resampling.LANCZOS);image=Image.new('RGBA',(512,512));image.paste(crop,((512-crop.width)//2,(512-crop.height)//2));prepared[role]=image
        record=dict(role=role,foreground_bbox_in_cell=list(box),source_box=[i%4*512,i//4*512,i%4*512+512,i//4*512+512],prepared_crop_size=list(crop.size));affine,_=cell_to_prepared(record,crop_size=crop.size);record['source_cell_to_prepared']=affine.tolist();records.append(record);affines[role]=affine
    restored,_,_=restore_cell_frames(prepared,dict(layout='4x2-turnaround-v1',views=records))
    return prepared,restored,affines,dict(views=records,rgba_inverse_exact=all(np.array_equal(restored[r],images[r]) for r in ROLES))


def landmark_prediction(views,observations):
    tracks={};errors=[]
    for label in observations.get('front',{}):
        train=[dict(role=r,pixel=observations[r][label]) for r in ('front','left','right') if label in observations.get(r,{})];fit=fit_free_feature({r:dict(matrix=v['matrix'],position=v['camera']['position'],scale=512) for r,v in views.items()},train);held=[]
        if 'point' in fit:
            for role in ('front_left','front_right'):
                if label in observations.get(role,{}):held.append(dict(role=role,pixels=float(np.linalg.norm(project_pixels([fit['point']],views[role]['matrix'])[0]-observations[role][label]))))
        errors.extend(p['pixels'] for p in held);tracks[label]=dict(training=fit,reserved=held)
    return dict(tracks=tracks,reserved_median_pixels=float(np.median(errors)) if errors else None,observations=len(errors),semantic_identity_confirmed=False)


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--domain',choices=['known','original'],required=True);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=False)
    manifest=dict(status='running',domain=args.domain,input_sha256={},code_sha256={p:sha(ROOT/p) for p in ('app/shared_orbit.py','app/sheet_geometry.py','scripts/benchmark_shared_orbit.py')},new_neural_inferences=0,shape_changed=False,painting_changed=False,applied_to_production=False,training_roles=list(CARDINALS),reserved_roles=list(RESERVED),fixed_perspective_fov=40,fixed_canonical_yaw=True,maximum_evaluations_per_start=900,starts_per_fit=2,
        limitation='Geometry/axes/center supplied, four masks fit one orbit and principal point. Original master is not drawing ground truth. One seedless deterministic optimizer protocol; no adoption from training overlap.')
    annotations_path=ROOT/'docs/annotations/head-landmarks-v1.json';annotations=json.loads(annotations_path.read_text());manifest['input_sha256'][str(annotations_path)]=sha(annotations_path);save(args.output/'manifest.json',manifest);summary={}
    for case,ident in CASES.items():
        out=args.output/case;out.mkdir();datasets={}
        if args.domain=='known':
            path=ROOT/'data/experiments/coherent-controls-v1'/case/'source.glb';parent=json.loads((path.parent/'report.json').read_text())
            if sha(path)!=parent['source_asset_sha256']:raise ValueError('Known source drift.')
            mesh=trimesh.load(path,force='mesh',process=False);manifest['input_sha256'][str(path)]=sha(path)
            for truth_family,size in [('perspective',2.35),('parallel',.72)]:
                truth=orbit_views(mesh,truth_family,[size,11.,11.,-7.]);renderer=SurfaceRenderer(mesh);refs={};positions={}
                try:
                    for role in ROLES:refs[role]=rgba_image(renderer.render(truth[role]['matrix'],512));positions[role]=renderer.render(truth[role]['matrix'],512,positions=True)
                finally:renderer.close()
                prepared,restored,affines,prep=emulate_preparation(refs);datasets[truth_family]=dict(raw=prepared,restored=restored,truth=truth,positions=positions,affines=affines,preparation=prep)
        else:
            path=ROOT/'data/models'/ident/'model-high.glb';stage_path=ROOT/'data/experiments/stage-quality-v4'/case/'report.json';stage=json.loads(stage_path.read_text())
            for p,digest in stage['input_sha256'].items():
                if sha(ROOT/p)!=digest:raise ValueError('Original source drift.')
            manifest['input_sha256'].update(stage['input_sha256']);manifest['input_sha256'][str(stage_path)]=sha(stage_path);mesh=trimesh.load(path,force='mesh',process=False)
            restored_path=ROOT/'data/experiments/sheet-coordinates-v2'/case;coordinate_report=json.loads((restored_path/'report.json').read_text());manifest['input_sha256'][str(restored_path/'report.json')]=sha(restored_path/'report.json')
            refs={r:Image.open(restored_path/f'{r}.png').convert('RGBA') for r in ROLES}
            for role in ROLES:manifest['input_sha256'][str(restored_path/f'{role}.png')]=sha(restored_path/f'{role}.png')
            observations={r:{label:map_pixels([pixel],np.array(coordinate_report['prepared_to_restored'][r]))[0].tolist() for label,pixel in v.get('points',{}).items()} for r,v in annotations['cases'][case]['views'].items()}
            datasets['drawing']=dict(restored=refs,observations=observations)
        result={}
        for truth_family,dataset in datasets.items():
            folder=out/truth_family;folder.mkdir();record=dict(variants={},preparation=dataset.get('preparation'),known_ground_truth=args.domain=='known');images={}
            for mode in ('raw','restored') if args.domain=='known' else ('restored',):
                for family in ('perspective','parallel'):
                    key=f'{mode}_{family}';print(case,truth_family,key,'FIT',flush=True);views,fit=fit_shared_orbit(mesh,dataset[mode],family);metrics={};points={};images[key]={};renderer=SurfaceRenderer(mesh,clay=True)
                    try:
                        for role in ROLES:
                            rgba=renderer.render(views[role]['matrix'],512);metrics[role]=silhouette_metrics(np.array(dataset[mode][role])[:,:,3]>128,rgba[:,:,3]>.5)
                            display_matrix=transform_camera(views[role]['matrix'],np.linalg.inv(dataset['affines'][role])) if mode=='raw' else views[role]['matrix'];images[key][role]=rgba_image(renderer.render(display_matrix,512))
                            if args.domain=='known':
                                position=dataset['positions'][role];valid=position[:,:,3]>.5;samples=position[valid,:3];samples=samples[np.linspace(0,len(samples)-1,min(2000,len(samples)),dtype=int)];expected=project_pixels(samples,dataset['truth'][role]['matrix'])
                                if mode=='raw':expected=map_pixels(expected,dataset['affines'][role])
                                error=np.linalg.norm(project_pixels(samples,views[role]['matrix'])-expected,axis=1);points[role]=dict(samples=len(samples),mean_pixels=float(error.mean()),p95_pixels=float(np.percentile(error,95)))
                    finally:renderer.close()
                    item=dict(fit=fit,metrics=metrics,cameras={r:dict(matrix=v['matrix'].tolist(),camera=v['camera']) for r,v in views.items()},reserved_mean_contour_pixels=float(np.mean([metrics[r]['contour_pixels'] for r in RESERVED])),reserved_mean_iou=float(np.mean([metrics[r]['iou'] for r in RESERVED])))
                    if args.domain=='known':item.update(camera_errors=points,reserved_mean_point_error_pixels=float(np.mean([points[r]['mean_pixels'] for r in RESERVED])))
                    else:item['landmarks']=landmark_prediction(views,dataset['observations'])
                    record['variants'][key]=item;print(case,truth_family,key,'RESULT',item['reserved_mean_contour_pixels'],item.get('reserved_mean_point_error_pixels'),item.get('landmarks',{}).get('reserved_median_pixels'),flush=True);save(folder/'report.json',record)
            columns=[('reference','Referencia: quadro comum')]+[(key,key.replace('raw','Recorte').replace('restored','Restaurado')) for key in images]
            board(folder/'comparison.jpg',columns,('front','front_left','back_right'),images,dataset['restored']);result[truth_family]=record;summary[case]=result;save(args.output/'summary.json',summary)
        save(out/'report.json',result)
    manifest.update(status='completed',source_unchanged=all(sha(ROOT/p)==d for p,d in manifest['input_sha256'].items()));save(args.output/'manifest.json',manifest)


if __name__=='__main__':main()
