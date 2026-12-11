"""Joint cardinal pose/point calibration, fixed frontal gauge, reserved obliques."""
import argparse,hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np,trimesh
from PIL import Image,ImageDraw,ImageFont
from scipy.ndimage import binary_erosion,distance_transform_edt
from app.joint_pose_points import joint_calibrate,propagated_views
from app.joint_calibration import signed_distance
from app.surface_anchors import fit_free_feature,SurfaceAnchorFitter
from app.head_projection import project_pixels
from app.head_crops import connected_upper_surface
from app.region_bundle import load_bundle_case
from app.texturing import SurfaceRenderer
from app.stage_quality import silhouette_metrics
from app.generation_lock import run_exclusive
from scripts.benchmark_stage_quality import CASES,ROLES,board,rgba_image


def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(p,data):Path(p).write_text(json.dumps(data,indent=2,allow_nan=False),encoding='utf-8')


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);args=p.parse_args();args.output.mkdir(parents=True,exist_ok=False)
    annotation_path=ROOT/'docs/annotations/head-landmarks-v1.json';annotations=json.loads(annotation_path.read_text(encoding='utf-8'))
    manifest=dict(status='running',input_sha256={str(annotation_path.relative_to(ROOT)):sha(annotation_path)},code_sha256={f:sha(ROOT/f) for f in ('app/joint_pose_points.py','app/joint_calibration.py','scripts/experiment_joint_calibration.py')},
        frontal_gauge='Camera, target, radius, focal and roll fixed; lateral yaw/pitch fitted within 8/6 degrees.',
        validation_policy='No reserved points or silhouettes in the fit. Half of each lateral correction propagates to corresponding obliques; front/back unchanged.',
        new_neural_inference=False,geometry_changed=False,painting_changed=False,applied_to_final_model=False,known_development_cases=True)
    summary={}
    for case,ident in CASES.items():
        folder=ROOT/'data/models'/ident;out=args.output/case;out.mkdir();bpath=ROOT/'data/experiments/stage-quality-v4'/case/'report.json';baseline=json.loads(bpath.read_text(encoding='utf-8'))
        for path,digest in baseline['input_sha256'].items():
            if sha(ROOT/path)!=digest:raise ValueError('Frozen model/reference drift.')
        manifest['input_sha256'].update(baseline['input_sha256']);manifest['input_sha256'][str(bpath.relative_to(ROOT))]=sha(bpath)
        masks,bundle=load_bundle_case(ROOT/'data/experiments/head-bundles-v1',case,ident,ROOT)
        for path in (ROOT/'data/experiments/head-bundles-v1/manifest.json',ROOT/'data/experiments/head-bundles-v1'/case/'report.json'):
            manifest['input_sha256'][str(path.relative_to(ROOT))]=sha(path)
        refs={r:Image.open(folder/'references'/f'{r}.png').convert('RGBA') for r in ROLES};master=trimesh.load(folder/'model-high.glb',force='mesh',process=False);cameras=baseline['baseline_camera_records'];fixed=propagated_views(cameras,np.zeros(4))
        if any(not np.allclose(fixed[r]['matrix'],baseline['fixed_matrices'][r],atol=1e-7) for r in ROLES):raise ValueError('Baseline physical cameras differ from frozen matrices.')
        report=dict(source=ident,variants={},applied_to_final_model=False,geometry_changed=False,painting_changed=False)
        annotation=annotations['cases'][case]
        if annotation['source']!=ident:raise ValueError('Wrong annotated object.')
        if not annotation['face_present']:
            if masks or annotation['views']:raise ValueError('Non-face control has facial evidence.')
            renderer=SurfaceRenderer(master,clay=True)
            try:im=rgba_image(renderer.render(fixed['front']['matrix'],512))
            finally:renderer.close()
            board(out/'comparison.jpg',[('reference','Referencia sem rosto'),('fixed','Mestre preservado')],['front'],dict(fixed=dict(front=im)),refs)
            report['reason']='No face; no pose/point calibration.'
        else:
            for role,view in annotation['views'].items():
                if sha(folder/'references'/f'{role}.png')!=view['reference_sha256']:raise ValueError('Annotation reference drift.')
            ep=ROOT/'data/experiments/regional-bundle-v3'/case/'report.json';extraction=json.loads(ep.read_text(encoding='utf-8'));manifest['input_sha256'][str(ep.relative_to(ROOT))]=sha(ep)
            head=connected_upper_surface(master,extraction['baseline_extraction']['plane_y']);extent=float(head.extents.max());proxy=head.simplify_quadric_decimation(face_count=8000) if len(head.faces)>8000 else head.copy()
            labels=list(annotation['views']['front']['points']);training={label:[dict(role=r,pixel=v['points'][label]) for r,v in annotation['views'].items() if r in ('front','left','right') and label in v['points']] for label in labels}
            validation={label:[dict(role=r,pixel=v['points'][label]) for r,v in annotation['views'].items() if r in ('front_left','front_right') and label in v['points']] for label in labels}
            boundary={};renderer=SurfaceRenderer(head,clay=True)
            try:
                for role in ('front','left','right'):
                    positions=renderer.render(fixed[role]['matrix'],512,positions=True);alpha=positions[:,:,3]>.5;edge=alpha&~binary_erosion(alpha);yy,xx=np.nonzero(edge&(positions[:,:,1]>head.bounds[0,1]+extent*.12));indices=np.linspace(0,len(xx)-1,min(96,len(xx))).astype(int)
                    target=masks[role]>128;boundary[role]=dict(points=positions[yy[indices],xx[indices],:3].astype(float),distance=signed_distance(target))
            finally:renderer.close()
            report['boundary_samples']={r:len(v['points']) for r,v in boundary.items()};windows={}
            for role,mask in masks.items():
                yy,xx=np.nonzero(mask>128);center=np.array([(xx.min()+xx.max())/2,(yy.min()+yy.max())/2]);edge=max(np.ptp(xx),np.ptp(yy))*1.5;windows[role]=np.clip(np.rint(np.r_[center-edge/2,center+edge/2]).astype(int),0,512)
            def measure(rgba,role):
                result=silhouette_metrics(np.asarray(refs[role])[:,:,3]>128,rgba[:,:,3]>.5)
                if role in windows:
                    x0,y0,x1,y1=windows[role];result['head_window']=silhouette_metrics(np.asarray(refs[role])[y0:y1,x0:x1,3]>128,rgba[y0:y1,x0:x1,3]>.5)
                return result
            versions=dict(fixed=dict(parameters=[0]*4,points={label:fit_free_feature(fixed,obs)['point'] for label,obs in training.items()}))
            for name,samples,center in [('scene_points',None,None),('scene_contour',boundary,None),('head_points',None,head.bounds.mean(0)),('head_contour',boundary,head.bounds.mean(0))]:
                versions[name]=joint_calibrate(cameras,training,extent,samples,center)
                if 'points' not in versions[name]:raise ValueError('Calibration could not initialize.')
            images={}
            for name,fit in versions.items():
                views=propagated_views(cameras,fit['parameters'],fit.get('orbit_center'));errors=[]
                for label,observations in validation.items():
                    point=fit['points'][label]
                    for observation in observations:
                        role=observation['role'];pixel=project_pixels([point],views[role]['matrix'])[0]
                        errors.append(dict(label=label,role=role,observed=observation['pixel'],predicted=pixel.tolist(),pixels=float(np.linalg.norm(pixel-observation['pixel']))))
                # Surface distance and visibility are evaluated, not hidden by a free point fit.
                fitter=SurfaceAnchorFitter(proxy,{r:views[r] for r in annotation['views']});surface={}
                for label,point in fit['points'].items():
                    nearest,distance,faces=trimesh.proximity.closest_point_naive(proxy,[point]);face=int(faces[0])
                    surface[label]=dict(distance_relative=float(distance[0]/extent),reserved_visible=bool(fitter.visibility([point],[proxy.face_normals[face]],validation[label])[0]),
                        limitation='Nearest-face normal and depth support; not semantic detection of existing eye/nose relief.')
                metrics={};images[name]={};renderer=SurfaceRenderer(master,clay=True)
                try:
                    for role in ROLES:
                        rgba=renderer.render(views[role]['matrix'],512);metrics[role]=measure(rgba,role);images[name][role]=rgba_image(rgba)
                finally:renderer.close()
                item=dict(fit=fit,reserved=errors,median_pixels=float(np.median([e['pixels'] for e in errors])),surface=surface,metrics=metrics)
                report['variants'][name]=item
                if name!='fixed':
                    # Deterministic training perturbations; no reserved coordinates used.
                    drift=[]
                    for scenario in range(4):
                        jitter={label:[dict(o,pixel=(np.asarray(o['pixel'])+np.array([1 if (i+j+scenario)%2 else -1,1 if (i+scenario//2)%2 else -1])*2).tolist()) for i,o in enumerate(obs)] for j,(label,obs) in enumerate(training.items())}
                        stress=joint_calibrate(cameras,jitter,extent,boundary if name.endswith('contour') else None,fit.get('orbit_center'))
                        if 'points' not in stress:drift.append(None);continue
                        stress_views=propagated_views(cameras,stress['parameters'],fit.get('orbit_center'))
                        drift.append(max(float(np.linalg.norm(project_pixels([stress['points'][e['label']]],stress_views[e['role']]['matrix'])[0]-e['predicted'])) for e in errors))
                    item['training_stress_prediction_drift_pixels']=drift
                    before=report['variants']['fixed'];global_stable=all(metrics[r]['iou']>=before['metrics'][r]['iou']-.005 and metrics[r]['contour_pixels']<=before['metrics'][r]['contour_pixels']*1.05 for r in ROLES)
                    head_stable=all(metrics[r]['head_window']['iou']>=before['metrics'][r]['head_window']['iou']-.005 and metrics[r]['head_window']['contour_pixels']<=before['metrics'][r]['head_window']['contour_pixels']*1.05 for r in windows)
                    points_pass=item['median_pixels']<=before['median_pixels']*.8 and all(e['pixels']<=min(6,b['pixels']+2) for e,b in zip(errors,before['reserved']))
                    sensitive=any(v is None or v>4 for v in drift);supported=all(v['distance_relative']<=.02 and v['reserved_visible'] for v in surface.values())
                    accepted=bool(points_pass and global_stable and head_stable and not sensitive and supported and not fit['prior_dependent'] and fit['optimizer_success'])
                    item['decision']=dict(accepted=accepted,points_pass=bool(points_pass),global_stable=global_stable,head_stable=head_stable,training_stress_pass=not sensitive,surface_supported=supported,data_identifiable=not fit['prior_dependent'],global_promotion=False)
                print(case,name,round(item['median_pixels'],3),item.get('decision',{}),flush=True)
            board(out/'comparison.jpg',[('reference','Referencia (entrada)'),('fixed','Mestre: cameras fixas'),('head_points','Orbita cabeca: pontos'),('head_contour','Orbita cabeca: contorno')],['front_left','front_right'],images,refs,masks)
            board(out/'scene-comparison.jpg',[('reference','Referencia (entrada)'),('fixed','Mestre: cameras fixas'),('scene_points','Orbita cena: pontos'),('scene_contour','Orbita cena: contorno')],['front_left','front_right'],images,refs,masks)
            sheet=Image.new('RGB',(1200,380),'#151923');draw=ImageDraw.Draw(sheet);font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',18)
            for row,role in enumerate(('front_left','front_right')):
                for col,name in enumerate(('fixed','head_points','head_contour')):
                    im=refs[role].copy();d=ImageDraw.Draw(im)
                    for entry in report['variants'][name]['reserved']:
                        if entry['role']!=role:continue
                        x,y=entry['observed'];px,py=entry['predicted'];d.line((x,y,px,py),fill='#ff4545',width=1);d.ellipse((x-1,y-1,x+1,y+1),fill='#19d47b');d.ellipse((px-1,py-1,px+1,py+1),fill='#ff4545')
                    x0,y0,x1,y1=windows[role];size=max(x1-x0,y1-y0);cx=(x0+x1)/2;cy=(y0+y1)/2;tile=im.crop((round(cx-size/2),round(cy-size/2),round(cx+size/2),round(cy+size/2))).resize((185,185));bg=Image.new('RGB',tile.size,'#eee9df');bg.paste(tile,mask=tile.getchannel('A'));sheet.paste(bg,(row*600+col*200+5,70));draw.text((row*600+col*200+5,40),name,font=font,fill='white')
            draw.text((8,8),'Entrada: verde observado | vermelho previsto. Metade esquerda/direita: obliquas.',font=font,fill='white');sheet.crop((0,0,1200,265)).save(out/'points.webp',quality=94)
        report['source_unchanged']=all(sha(ROOT/p)==d for p,d in baseline['input_sha256'].items());summary[case]=report;save(out/'report.json',report);save(args.output/'summary.json',summary)
    manifest.update(status='completed',source_unchanged=all(sha(ROOT/p)==d for p,d in manifest['input_sha256'].items()));save(args.output/'manifest.json',manifest)


if __name__=='__main__':run_exclusive(main)
