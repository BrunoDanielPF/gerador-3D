"""Measure assisted eye/muzzle surface probes and test front-preserving head edits."""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np,trimesh
from PIL import Image
from scipy.spatial import cKDTree
from app.regional_ray_field import fit_ray_depth,regional_ray_deform
from app.head_crops import connected_upper_surface
from app.region_bundle import load_bundle_case
from app.head_projection import project_pixels
from app.stage_quality import silhouette_metrics
from app.texturing import SurfaceRenderer
from app.asset_attributes import load_paint_mesh
from app.generation_lock import run_exclusive
from scripts.benchmark_stage_quality import CASES,ROLES,board,rgba_image
from scripts.experiment_projective_bands import sha,save


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=False)
    annotation_path=ROOT/'docs/annotations/head-landmarks-v1.json'
    annotations=json.loads(annotation_path.read_text(encoding='utf-8'))
    manifest=dict(status='running',input_sha256={str(annotation_path):sha(annotation_path)},
        code_sha256={p:sha(ROOT/p) for p in ('app/regional_ray_field.py','scripts/experiment_regional_rays.py','app/head_crops.py')},
        training_roles=['front','left','right'],reserved_landmark_roles=['front_left','front_right'],
        reserved_silhouette_roles=['front_left','back_left','back_right','front_right'],strengths=[.25,.5],
        fit_depth_bound_head_extent=.1,field_displacement_bound_head_extent=.025,
        known_development_cases=True,applied_to_production=False,new_neural_inference=False,
        limitation='Assisted source-image landmarks identify surface probes, not detected anatomical relief in the mesh. Fixed cameras are inherited from known references.')
    save(args.output/'manifest.json',manifest);summary={}
    for case,ident in CASES.items():
        out=args.output/case;out.mkdir();folder=ROOT/'data/models'/ident
        baseline_path=ROOT/'data/experiments/stage-quality-v4'/case/'report.json'
        baseline=json.loads(baseline_path.read_text(encoding='utf-8'))
        for name,digest in baseline['input_sha256'].items():
            if sha(ROOT/name)!=digest:raise ValueError('Frozen source drift.')
        manifest['input_sha256'].update(baseline['input_sha256']);manifest['input_sha256'][str(baseline_path)]=sha(baseline_path)
        mesh=trimesh.load(folder/'model-high.glb',force='mesh',process=False)
        matrices={r:np.asarray(m) for r,m in baseline['fixed_matrices'].items()}
        eye=np.asarray(baseline['baseline_camera_records']['front']['position'])
        refs={r:Image.open(folder/'references'/f'{r}.png').convert('RGBA') for r in ROLES}
        annotation=annotations['cases'][case]
        masks,bundle=load_bundle_case(ROOT/'data/experiments/head-bundles-v1',case,ident,ROOT)
        for role in masks:
            path=ROOT/'data/experiments/head-bundles-v1'/case/'masks'/f'{role}.png'
            manifest['input_sha256'][str(path)]=sha(path)
        report=dict(source=ident,tracks={},variants={},painting_changed=False,applied_to_final_model=False)
        def render(candidate,clay=True):
            renderer=SurfaceRenderer(candidate,clay=clay);metrics={};images={};positions=None
            try:
                for role in ROLES:
                    rgba=renderer.render(matrices[role],512);images[role]=rgba_image(rgba)
                    entry=silhouette_metrics(np.asarray(refs[role])[:,:,3]>128,rgba[:,:,3]>.5)
                    if role in masks:
                        yy,xx=np.nonzero(masks[role]>128);margin=10
                        x0,x1=max(0,xx.min()-margin),min(512,xx.max()+margin+1)
                        y0,y1=max(0,yy.min()-margin),min(512,yy.max()+margin+1)
                        entry['head_window']=silhouette_metrics(np.asarray(refs[role])[y0:y1,x0:x1,3]>128,rgba[y0:y1,x0:x1,3]>.5)
                    metrics[role]=entry
                if clay:positions=renderer.render(matrices['front'],512,positions=True)
            finally:renderer.close()
            return metrics,images,positions
        base_metrics,base_images,positions=render(mesh)
        images={'base':base_images}
        report['baseline_metrics']=base_metrics
        # Paired LOD0 clay/color renders distinguish appearance from dense-source form.
        lod=load_paint_mesh(folder/'model.glb')
        _,images['lod_gray'],_=render(lod)
        _,images['paint'],_=render(lod,False)
        board(out/'stages.jpg',[('reference','Referencia'),('base','Mestre denso'),('lod_gray','LOD0 cinza'),('paint','Mesmo LOD0: pintura')],
            ('front','front_left','front_right'),images,refs,masks or None)
        if not annotation['face_present']:
            report['reason']='Non-face control: no facial fit or edit.'
        else:
            extraction_path=ROOT/'data/experiments/regional-bundle-v3'/case/'report.json'
            extraction=json.loads(extraction_path.read_text(encoding='utf-8'));manifest['input_sha256'][str(extraction_path)]=sha(extraction_path)
            neck=extraction['baseline_extraction']['plane_y'];head=connected_upper_surface(mesh,neck);extent=float(head.extents.max())
            distance,_=cKDTree(head.vertices).query(mesh.vertices);selected=distance<1e-8
            fade=np.clip((mesh.vertices[:,1]-neck)/(extent*.15),0,1);weights=selected*fade*fade*(3-2*fade)
            tree=cKDTree(mesh.vertices);indices=[];controls=[];shifts=[]
            for label,pixel in annotation['views']['front']['points'].items():
                xy=np.rint(pixel).astype(int)
                if positions[xy[1],xy[0],3]<.5:
                    report['tracks'][label]=dict(eligible=False,reason='Frontal observation misses surface.');continue
                _,index=tree.query(positions[xy[1],xy[0],:3]);point=mesh.vertices[index]
                observations=[]
                for role in ('left','right'):
                    view=annotation['views'].get(role,{})
                    if label in view.get('points',{}):observations.append(dict(role=role,matrix=matrices[role],pixel=view['points'][label]))
                if not observations or weights[index]<=0:
                    report['tracks'][label]=dict(eligible=False,reason='Missing lateral observation or protected source point.');continue
                fit=fit_ray_depth(point,eye,matrices['front'],observations,extent)
                front_error=float(np.linalg.norm(project_pixels([point],matrices['front'])[0]-pixel))
                eligible=fit['training_consistent'] and front_error<=2
                report['tracks'][label]=dict(eligible=eligible,vertex_index=int(index),front_probe_error_pixels=front_error,
                    fit=fit,source_point=point.tolist(),semantic_mesh_feature_confirmed=False)
                controls.append(point);indices.append((label,int(index)));shifts.append(fit['depth_delta'])
            report['region']=dict(neck_y=neck,head_extent=extent,selected_vertices=int(selected.sum()),weighted_vertices=int((weights>0).sum()))
            report['training_eligible']=bool(len(indices)>=2 and all(v.get('eligible',False) for v in report['tracks'].values()))
            if controls:
                for strength in (.25,.5):
                    candidate,quality=regional_ray_deform(mesh,matrices['front'],eye,controls,shifts,weights,extent,strength)
                    metrics,renders,_=render(candidate);key=str(strength);images[key]=renders;reserved=[]
                    for label,index in indices:
                        for role in ('front_left','front_right'):
                            point=annotation['views'].get(role,{}).get('points',{}).get(label)
                            if point is None:continue
                            before=float(np.linalg.norm(project_pixels([mesh.vertices[index]],matrices[role])[0]-point))
                            after=float(np.linalg.norm(project_pixels([candidate.vertices[index]],matrices[role])[0]-point))
                            reserved.append(dict(label=label,role=role,before=before,after=after))
                    stable=all(metrics[r]['iou']>=base_metrics[r]['iou']-.005 and metrics[r]['contour_pixels']<=base_metrics[r]['contour_pixels']*1.05 for r in ROLES)
                    local_stable=all(metrics[r]['head_window']['iou']>=base_metrics[r]['head_window']['iou']-.005 and metrics[r]['head_window']['contour_pixels']<=base_metrics[r]['head_window']['contour_pixels']*1.05 for r in masks)
                    before=float(np.median([v['before'] for v in reserved])) if reserved else None
                    after=float(np.median([v['after'] for v in reserved])) if reserved else None
                    point_gate=bool(reserved and after<=before*.8 and all(v['after']<=min(6,v['before']+2) for v in reserved))
                    accepted=bool(report['training_eligible'] and point_gate and stable and local_stable and quality['quality']['accepted'] and quality['outside_region_exact'] and quality['max_front_vertex_error_pixels']<=.0001)
                    report['variants'][key]=dict(geometry=quality,metrics=metrics,reserved_probes=reserved,median_before=before,median_after=after,
                        global_stable=stable,head_window_stable=local_stable,probe_gate=point_gate,accepted=accepted,global_promotion=False,
                        limitation='Transferred surface probes do not certify actual eye/nose relief identity or visibility.')
                    candidate.export(out/f'candidate-{strength}.glb')
                    print(case,strength,'probe median',before,'->',after,'training eligible',report['training_eligible'],'accepted',accepted,flush=True)
                board(out/'comparison.jpg',[('reference','Referencia'),('base','Mestre denso'),('0.25','Regional 25%'),('0.5','Regional 50%')],('front','front_left','front_right'),images,refs,masks)
        for role,view in annotation['views'].items():
            if sha(folder/'references'/f'{role}.png')!=view['reference_sha256']:raise ValueError('Annotation image drift.')
        report['source_unchanged']=all(sha(ROOT/p)==d for p,d in baseline['input_sha256'].items())
        summary[case]=report;save(out/'report.json',report);save(args.output/'summary.json',summary)
    manifest.update(status='completed',source_unchanged=all(sha(ROOT/p)==d for p,d in manifest['input_sha256'].items()));save(args.output/'manifest.json',manifest)


if __name__=='__main__':run_exclusive(main)
