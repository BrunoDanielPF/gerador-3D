"""Assisted semantic tracks: silhouette registration, reserved points, shape gates."""
import argparse,hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT))
import numpy as np,trimesh
from PIL import Image,ImageDraw,ImageFont
from scipy.spatial import cKDTree
from app.semantic_tracks import evaluate_track,register_head_projection,displacement_field,screen_shape_trial
from app.head_crops import connected_upper_surface
from app.region_bundle import load_bundle_case
from app.head_projection import project_pixels
from app.surface_anchors import SurfaceAnchorFitter,deformation_quality
from app.stage_quality import silhouette_metrics
from app.texturing import SurfaceRenderer
from app.generation_lock import run_exclusive
from scripts.benchmark_stage_quality import CASES,ROLES,board,rgba_image


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def save(path,data):Path(path).write_text(json.dumps(data,indent=2,allow_nan=False),encoding='utf-8')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--annotations',type=Path,required=True)
    parser.add_argument('--bundles',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=False)
    annotations=json.loads(args.annotations.read_text(encoding='utf-8'))
    manifest=dict(status='running',annotations=str(args.annotations),annotations_sha256=sha(args.annotations),input_sha256={},code_sha256={f:sha(ROOT/f) for f in ('app/semantic_tracks.py','scripts/experiment_semantic_correspondences.py','app/surface_anchors.py')},
        registration='Silhouettes only; 8px translation, 6% scale bounds. Reserved silhouettes used; reserved landmarks excluded.',
        applied_to_final_model=False,new_neural_inference=False,known_development_cases=True)
    summary={};font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',18)
    for case,ident in CASES.items():
        folder=ROOT/'data/models'/ident;out=args.output/case;out.mkdir()
        baseline_path=ROOT/'data/experiments/stage-quality-v4'/case/'report.json'
        baseline=json.loads(baseline_path.read_text(encoding='utf-8'))
        for path,digest in baseline['input_sha256'].items():
            if sha(ROOT/path)!=digest:raise ValueError('Frozen source drift.')
            manifest['input_sha256'][path]=digest
        manifest['input_sha256'][str(baseline_path.relative_to(ROOT))]=sha(baseline_path)
        mask_data,bundle=load_bundle_case(args.bundles,case,ident,ROOT)
        for path in (args.bundles/'manifest.json',args.bundles/case/'report.json'):
            manifest['input_sha256'][str(path)]=sha(path)
        annotation=annotations['cases'][case]
        if annotation['source']!=ident:raise ValueError('Annotation source mismatch.')
        report=dict(source=ident,tracks={},registration={},shape_trials=[],applied_to_final_model=False,painting_changed=False)
        refs={r:Image.open(folder/'references'/f'{r}.png').convert('RGBA') for r in ROLES}
        master=trimesh.load(folder/'model-high.glb',force='mesh',process=False)
        matrices={r:np.asarray(m) for r,m in baseline['fixed_matrices'].items()}
        if not annotation['face_present']:
            if annotation['views'] or mask_data:raise ValueError('Non-face control cannot have facial observations.')
            renderer=SurfaceRenderer(master,clay=True)
            try:image=rgba_image(renderer.render(matrices['front'],512))
            finally:renderer.close()
            board(out/'comparison.jpg',[('reference','Referencia sem rosto'),('master','Mestre preservado')],['front'],dict(master=dict(front=image)),refs)
            report['reason']='No facial observations; no registration or shape trial.'
            report['source_unchanged']=True
            summary[case]=report;save(out/'report.json',report);continue
        for role,view in annotation['views'].items():
            if sha(folder/'references'/f'{role}.png')!=view['reference_sha256']:raise ValueError('Annotation reference drift.')
        extraction_path=ROOT/'data/experiments/regional-bundle-v3'/case/'report.json'
        extraction=json.loads(extraction_path.read_text(encoding='utf-8'))
        manifest['input_sha256'][str(extraction_path.relative_to(ROOT))]=sha(extraction_path)
        neck=extraction['baseline_extraction']['plane_y'];head=connected_upper_surface(master,neck)
        proxy=head.simplify_quadric_decimation(face_count=8000) if len(head.faces)>8000 else head.copy()
        report['proxy']=dict(triangles=len(proxy.faces),neck_y=neck,method='Connected upper component; 8k proxy used only for surface anchors, dense master remains the shape control.')
        roles=list(annotation['views']);raw={};registered=dict(matrices);renderer=SurfaceRenderer(head,clay=True)
        try:
            for role in roles:raw[role]=renderer.render(matrices[role],512)
        finally:renderer.close()
        for role in roles:
            registered[role],report['registration'][role]=register_head_projection(matrices[role],raw[role][:,:,3]>.5,mask_data[role]>128)
        versions=dict(fixed=matrices,registered=registered);images={};metrics={}
        windows={}
        for role,mask in mask_data.items():
            yy,xx=np.nonzero(mask>128);center=np.array([(xx.min()+xx.max())/2,(yy.min()+yy.max())/2]);edge=max(np.ptp(xx),np.ptp(yy))*1.5
            windows[role]=np.clip(np.rint(np.r_[center-edge/2,center+edge/2]).astype(int),0,512)
        def measured(rgba,role):
            entry=silhouette_metrics(np.asarray(refs[role])[:,:,3]>128,rgba[:,:,3]>.5)
            if role in windows:
                x0,y0,x1,y1=windows[role];entry['head_window']=silhouette_metrics(np.asarray(refs[role])[y0:y1,x0:x1,3]>128,rgba[y0:y1,x0:x1,3]>.5)
            return entry
        for version,projection in versions.items():
            views={r:dict(matrix=projection[r],position=baseline['baseline_camera_records'][r]['position'],scale=512) for r in roles}
            fitter=SurfaceAnchorFitter(proxy,views);tracks={}
            for label in annotation['views']['front']['points']:
                training=[dict(role=r,pixel=v['points'][label]) for r,v in annotation['views'].items() if r in ('front','left','right') and label in v['points']]
                validation=[dict(role=r,pixel=v['points'][label]) for r,v in annotation['views'].items() if r in ('front_left','front_right') and label in v['points']]
                tracks[label]=evaluate_track(views,training,validation,fitter,annotations['uncertainty_pixels'])
            report['tracks'][version]=tracks
            print(case,version,[(label,t['classification'],[round(e['pixels'],2) for e in t.get('reserved_free',[])]) for label,t in tracks.items()],flush=True)
            images[version]={};metrics[version]={};renderer=SurfaceRenderer(master,clay=True)
            try:
                for role in ROLES:
                    rgba=renderer.render(projection[role],512);images[version][role]=rgba_image(rgba)
                    metrics[version][role]=measured(rgba,role)
            finally:renderer.close()
        # Assisted input annotations and free held-out predictions, on original images.
        evidence=Image.new('RGB',(1500,370),'#151923');draw=ImageDraw.Draw(evidence)
        for index,role in enumerate(roles):
            im=refs[role].copy();painter=ImageDraw.Draw(im)
            for label,point in annotation['views'][role]['points'].items():
                x,y=point;painter.ellipse((x-1.5,y-1.5,x+1.5,y+1.5),fill='#27d674')
            for version,color in [('fixed','#ff4a50'),('registered','#26baff')]:
                for track in report['tracks'][version].values():
                    for record in track.get('reserved_free',[]):
                        if record['role']!=role:continue
                        x,y=record['predicted'];painter.ellipse((x-1.5,y-1.5,x+1.5,y+1.5),outline=color,width=1)
            yy,xx=np.nonzero(mask_data[role]>128);edge=max(np.ptp(xx),np.ptp(yy))*1.4;center=np.array([(xx.min()+xx.max())/2,(yy.min()+yy.max())/2]);crop=np.rint(np.r_[center-edge/2,center+edge/2]).astype(int)
            tile=im.crop(crop).resize((290,290));bg=Image.new('RGB',tile.size,'#eee9df');bg.paste(tile,mask=tile.getchannel('A'));evidence.paste(bg,(index*300+5,60));draw.text((index*300+5,35),role,font=font,fill='white')
        draw.text((8,6),'Entrada anotada: verde | previsao reservada: vermelho fixa, azul registrada',font=font,fill='white');evidence.save(out/'correspondences.webp',quality=94)
        # Same dense master before/after diagnostic projection, without pretending a shape edit.
        held=['front_left','front_right'];columns=[('reference','Referencia (entrada)'),('fixed','Mestre: projecao fixa'),('registered','Mesmo mestre: registrada')]
        board(out/'comparison.jpg',columns,held,images,refs,mask_data)
        # Select controls on TRAINING evidence only. Held-out failures are evaluated
        # after the trial and cannot choose points, strengths or correspondences.
        eligible={label:t for label,t in report['tracks']['registered'].items() if t['training_eligible']}
        report['eligible_features']=list(eligible)
        # Multiple independent anatomical controls, including muzzle, are required.
        if len(eligible)<2 or not any('eye' in label for label in eligible) or not any('nose' in label or 'nostril' in label for label in eligible):
            report['shape_trial_reason']='Insufficient training-consistent eye and muzzle surface controls; no shape trial.'
        else:
            controls=np.array([t['surface']['point'] for t in eligible.values()]);targets=np.array([t['free']['point'] for t in eligible.values()]);extent=float(head.extents.max())
            distance,_=cKDTree(head.vertices).query(master.vertices);selected=distance<1e-8
            weights=selected*np.clip((master.vertices[:,1]-neck)/(extent*.15),0,1)
            for strength in (.25,.5):
                candidate=master.copy();candidate.vertices+=displacement_field(master.vertices,controls,targets,extent*.25,extent*.03,weights,strength)
                quality=deformation_quality(master,candidate);reserved=[];anchor_observations=[]
                for label,track in report['tracks']['registered'].items():
                    if 'point' not in track.get('surface',{}):continue
                    point=np.asarray([track['surface']['point']]);w=np.clip((point[:,1]-neck)/(extent*.15),0,1)
                    moved=point+displacement_field(point,controls,targets,extent*.25,extent*.03,w,strength)
                    anchor_observations.append((track,moved))
                    for entry in track['reserved_surface']:
                        predicted=project_pixels(moved,registered[entry['role']])[0]
                        reserved.append(dict(label=label,role=entry['role'],before=entry['pixels'],after=float(np.linalg.norm(predicted-entry['observed']))))
                candidate_proxy=proxy.copy();proxy_weights=np.clip((proxy.vertices[:,1]-neck)/(extent*.15),0,1)
                candidate_proxy.vertices+=displacement_field(proxy.vertices,controls,targets,extent*.25,extent*.03,proxy_weights,strength)
                visibility_fitter=SurfaceAnchorFitter(candidate_proxy,{r:dict(matrix=registered[r],position=baseline['baseline_camera_records'][r]['position'],scale=512) for r in roles})
                visible=all(bool(visibility_fitter.visibility(moved,[candidate_proxy.face_normals[track['surface']['face']]],track['validation'])[0]) for track,moved in anchor_observations)
                silhouette={};renders={};renderer=SurfaceRenderer(candidate,clay=True)
                try:
                    for role in ROLES:
                        rgba=renderer.render(registered[role],512);silhouette[role]=measured(rgba,role);renders[role]=rgba_image(rgba)
                finally:renderer.close()
                stable=all(silhouette[r]['iou']>=metrics['registered'][r]['iou']-.005 and silhouette[r]['contour_pixels']<=metrics['registered'][r]['contour_pixels']*1.05 for r in ROLES)
                regional_stable=all(silhouette[r]['head_window']['iou']>=metrics['registered'][r]['head_window']['iou']-.005 and silhouette[r]['head_window']['contour_pixels']<=metrics['registered'][r]['head_window']['contour_pixels']*1.05 for r in windows)
                decision=screen_shape_trial(reserved,stable,regional_stable,quality['accepted'],visible)
                trial=dict(strength=strength,quality=quality,reserved=reserved,**decision,global_silhouette_stable=stable,regional_silhouette_stable=regional_stable,anchors_visible=visible,outside_region_exact=bool(np.array_equal(candidate.vertices[~selected],master.vertices[~selected])),limitation='Transferred surface-anchor positions, not an automatic detector of existing mesh eye/nose relief. No self-intersection certification.')
                report['shape_trials'].append(trial);candidate.export(out/f'shape-{strength}.glb');images[str(strength)]=renders
            board(out/'shape-comparison.jpg',[('reference','Referencia'),('registered','Controle registrado'),('0.25','Forma 25%'),('0.5','Forma 50%')],held,images,refs,mask_data)
        report['global_silhouette_metrics']=metrics
        report['source_unchanged']=all(sha(ROOT/path)==digest for path,digest in baseline['input_sha256'].items())
        summary[case]=report;save(out/'report.json',report);save(args.output/'summary.json',summary)
    manifest.update(status='completed',source_unchanged=all(sha(ROOT/path)==digest for path,digest in manifest['input_sha256'].items()))
    save(args.output/'summary.json',summary);save(args.output/'manifest.json',manifest)


if __name__=='__main__':run_exclusive(main)
